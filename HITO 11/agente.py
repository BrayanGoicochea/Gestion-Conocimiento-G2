"""HITO 11 - Agente con herramientas (LangGraph + Groq).

El agente decide qué herramientas usar (documentos en ChromaDB y/o grafo en Neo4j),
las ejecuta y redacta una respuesta con citas [Fuente: ...] y [Grafo: ...].
"""
import json
import os
import re
import sys
import time
from typing import TypedDict

try:  # Python valida los certificados TLS igual que Windows (necesario para Neo4j AuraDB en algunos equipos)
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(RAIZ, ".env"))
# Si el modelo ya está descargado, no consultar Hugging Face al cargar (arranque más rápido)
if os.environ.get("MODO_CHROMA") == "1" and os.path.isdir(os.path.expanduser("~/.cache/huggingface/hub/models--BAAI--bge-m3")):
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path.insert(0, os.path.join(RAIZ, "INTERFAZ"))
sys.path.insert(0, os.path.join(RAIZ, "HITO 10"))

import graphrag  # noqa: E402  (HITO 10: consultas al grafo y verificación de citas)
import motor_rag as motor  # noqa: E402  (búsqueda semántica y reglas de redacción)
sys.path.insert(0, os.path.join(RAIZ, "HITO 11"))
import seguridad  # noqa: E402
import usos  # noqa: E402  (usos registrados de cada planta del catálogo)

MODELO_DECISION = "openai/gpt-oss-20b"

HERRAMIENTAS = [
    {"type": "function", "function": {
        "name": nombre, "description": descripcion,
        "parameters": {"type": "object", "required": ["consulta"],
                       "properties": {"consulta": {"type": "string", "description": "Pregunta clara y autónoma en español"}}}}}
    for nombre, descripcion in (
        ("buscar_documentos", "Busca texto en los documentos. Úsala siempre."),
        ("consultar_grafo", "Consulta relaciones en el grafo: planta, dolencia que trata, parte usada, preparación, "
                            "familia, nombre científico o tsafiqui. Úsala para relaciones y preguntas de varios saltos."),
    )
]

REGLA_GRAFO = ("\n11. También recibirás HECHOS DEL GRAFO. Todo dato tomado de un hecho debe terminar con su cita "
               "copiada exactamente: [Grafo: sujeto -RELACION-> objeto | archivo.pdf].\n"
               "12. Ante '¿qué es bueno para X?', responde con las plantas cuyo uso para ese malestar o uno "
               "relacionado aparezca en los hechos o fragmentos, como usos tradicionales registrados. Solo di que no "
               "hay información si ninguno menciona algo relacionado.")

NOTA_SERPIENTE = ("\n\n_Uso tradicional registrado, sin eficacia clínica demostrada: una mordedura real necesita "
                  "atención médica urgente._")

# (palabras en la pregunta sin tildes, patrón de las dolencias del grafo)
MALESTARES = [
    (r"estomago|barriga|digest|gastri|abdom|colico|diarrea|intestin|indigest|parasit",
     r"est[oó]ma|digesti|g[aá]stri|c[oó]lico|diarrea|intestin|abdom"),
    (r"\btos\b|gripe|resfri|respirat|bronq|pulmon|asma|garganta", r"\\btos\\b|gripe|resfri|respirat|bronq|pulm|asma|garganta"),
    (r"piel|herida|cutane|grano|hongo|quemadura|sarpullido", r"piel|herida|cut[aá]ne|grano|hongo|quemad|derm"),
    (r"cabeza|migrana|jaqueca", r"cabeza|migra|jaqueca"),
    (r"hueso|articul|reuma|muscul|golpe|artritis", r"hueso|articula|reuma|muscul|golpe|artritis"),
    (r"fiebre|calentura", r"fiebre|febr"),
    (r"rinon|urinari|orina|vejiga|prostata", r"ri[ñn][oó]n|urinari|orina|vejiga|pr[oó]stata"),
    (r"nervi|estres|ansiedad|insomnio|dormir", r"nervi|estr[eé]s|ansiedad|insomnio|sue[ñn]o"),
    (r"serpiente|culebra|vibora|ofid", r"serpiente|ofid|culebra"),
]

_neo4j = {}


class Estado(TypedDict, total=False):
    pregunta: str
    previa: str
    reescribir: bool
    api_key: str
    k: int
    plantas: list
    solo_foco: bool
    consulta: str
    herramientas: list
    evidencia: list
    traza: dict
    hechos: list
    aviso: str
    respuesta: str
    error: str
    t_llm: float


def cliente_groq(api_key):
    from groq import Groq
    return Groq(api_key=api_key, timeout=60, max_retries=6)


def grafo_conectado():
    """Conexión única a Neo4j y lista de nombres de nodos."""
    if "driver" not in _neo4j:
        driver = graphrag.conectar_neo4j()
        _neo4j.update(driver=driver, nombres=graphrag.cargar_nombres(driver))
    return _neo4j["driver"], _neo4j["nombres"]


def hechos_por_malestar(driver, pregunta):
    """Relaciones TRATA_A de las dolencias relacionadas con el malestar preguntado."""
    q = motor.normalizar(pregunta)
    patrones = [grafo for clave, grafo in MALESTARES if re.search(clave, q)]
    if not patrones:
        return []
    with driver.session() as s:
        filas = s.run("MATCH (p)-[r:TRATA_A]->(d) WHERE toLower(d.nombre) =~ $patron "
                      "RETURN p.nombre AS s, d.nombre AS o, r.fuente AS f ORDER BY s LIMIT 20",
                      patron=".*(" + "|".join(patrones) + ").*")
        return [{"sujeto": f["s"], "relacion": "TRATA_A", "objeto": f["o"], "fuente": f["f"] or "grafo"}
                for f in filas]


def decidir(e):
    consulta, herramientas = e["pregunta"], ["buscar_documentos", "consultar_grafo"]
    if e.get("api_key") and e.get("reescribir", True):
        try:
            r = cliente_groq(e["api_key"]).chat.completions.create(
                model=MODELO_DECISION, temperature=0, max_completion_tokens=800, reasoning_effort="low",
                tools=HERRAMIENTAS, tool_choice="required",
                messages=[{"role": "system", "content": "Eres un agente sobre medicina ancestral Tsáchila. Elige las "
                           "herramientas necesarias. Corrige faltas y, si es un seguimiento, completa la pregunta."},
                          {"role": "user", "content": f"Pregunta anterior: {e.get('previa') or '(ninguna)'}\n"
                                                      f"Pregunta: {e['pregunta']}"}])
            llamadas = r.choices[0].message.tool_calls or []
            if llamadas:
                consulta = json.loads(llamadas[0].function.arguments).get("consulta") or consulta
        except Exception:  # si falla la decisión, se usan ambas herramientas
            pass
    return {"herramientas": herramientas, "consulta": consulta, "hechos": []}


def buscar_documentos(e):
    plantas = e.get("plantas") or motor.detectar_plantas(f"{e['pregunta']} {e['consulta']}")
    evidencia, traza = motor.recuperar(e["pregunta"], k=e.get("k", 4), plantas_foco=plantas,
                                       solo_foco=e.get("solo_foco", False) and bool(plantas),
                                       pregunta_busqueda=e["consulta"])
    return {"evidencia": evidencia, "traza": traza}


def fuente_grafo_disponible(hecho):
    """Solo utilizar relaciones cuya fuente documental exista en el corpus."""
    nombre = hecho.get("fuente", "")
    return bool(nombre and os.path.basename(nombre) == nombre and nombre.lower().endswith(".pdf")
                and os.path.isfile(os.path.join(RAIZ, "Archivos", "corpus_rag_tsachila", nombre)))


def consultar_grafo(e):
    try:
        driver, nombres = grafo_conectado()
        entidades = graphrag.detectar_entidades(f"{e['consulta']} {e['pregunta']}", nombres)
        hechos = hechos_por_malestar(driver, f"{e['pregunta']} {e['consulta']}")
        if hechos:  # con malestar identificado, solo se suman las plantas nombradas en la pregunta
            entidades = [n for n in entidades if n["etiqueta"] == "Planta"]
        hechos += [h for h in (graphrag.expandir_entidades(driver, entidades) if entidades else [])
                   if h not in hechos]
        # Salto adicional: familia y nombre científico de las plantas halladas
        plantas = list(dict.fromkeys(h["sujeto"] for h in hechos))[:8]
        if plantas:
            with driver.session() as s:
                filas = s.run("MATCH (p:Planta)-[r:PERTENECE_A_FAMILIA|TIENE_NOMBRE_CIENTIFICO]->(x) "
                              "WHERE p.nombre IN $p RETURN p.nombre AS s, type(r) AS rel, x.nombre AS o, "
                              "r.fuente AS f LIMIT 16", p=plantas)
                for f in filas:
                    h = {"sujeto": f["s"], "relacion": f["rel"], "objeto": f["o"], "fuente": f["f"] or "grafo"}
                    if h not in hechos:
                        hechos.append(h)
        # Los hechos de la planta nombrada van primero y completos
        propios = [h for p in plantas_nombradas(e["pregunta"]) for h in usos.hechos_de_planta(p)]
        candidatos = propios + [h for h in hechos if h not in propios]
        hechos = [h for h in candidatos if fuente_grafo_disponible(h)]
        if not hechos:
            aviso = "El grafo no aportó relaciones con una fuente documental disponible para esta pregunta."
        elif len(hechos) < len(candidatos):
            aviso = "Se omitieron relaciones del grafo cuya fuente no está disponible en el corpus."
        else:
            aviso = ""
        return {"hechos": hechos[:40], "aviso": aviso}
    except Exception as error:
        _neo4j.clear()
        return {"hechos": [], "aviso": f"Neo4j no disponible ({type(error).__name__}); se usaron solo los documentos."}


def redactar(e):
    if not e.get("api_key"):
        return {"respuesta": "", "t_llm": 0.0}
    usuario = motor.construir_mensaje_usuario(e["consulta"], e["evidencia"], e["pregunta"])
    sistema = motor.PROMPT_SISTEMA
    if e.get("hechos"):
        sistema += REGLA_GRAFO
        usuario = "HECHOS DEL GRAFO:\n" + "\n".join(
            f"- {graphrag.formatear_hecho(h)}  Cita: {graphrag.cita_grafo(h)}" for h in e["hechos"]) + "\n\n" + usuario
    t0 = time.time()
    try:
        r = cliente_groq(e["api_key"]).chat.completions.create(
            model=motor.MODELO_LLM, temperature=0.1, max_completion_tokens=3000, reasoning_effort="low",
            messages=[{"role": "system", "content": sistema}, {"role": "user", "content": usuario}])
        texto = (r.choices[0].message.content or "").strip() or motor.MENSAJE_SIN_EVIDENCIA
        texto = re.sub("[\u200b\u200c\u200d\u2060\ufeff]", "", texto)  # caracteres invisibles
        texto = re.sub("[\u2010\u2011\u2012\u2013]", "-", texto)  # guiones que rompen la verificación de citas
        return {"respuesta": texto, "t_llm": time.time() - t0}
    except Exception as error:
        codigo = getattr(error, "status_code", None)
        nombre = type(error).__name__.lower()
        if codigo == 429:
            categoria = "limite"
        elif codigo in (401, 403):
            categoria = "autenticacion"
        elif "timeout" in nombre:
            categoria = "tiempo"
        else:
            categoria = "servicio"
        return {"respuesta": "", "t_llm": 0.0, "error": categoria}


def construir_agente():
    g = StateGraph(Estado)
    for nombre, funcion in (("decidir", decidir), ("documentos", buscar_documentos),
                            ("grafo", consultar_grafo), ("redactar", redactar)):
        g.add_node(nombre, funcion)
    g.add_edge(START, "decidir")
    g.add_edge("decidir", "documentos")
    g.add_conditional_edges("documentos",
                            lambda e: "grafo" if "consultar_grafo" in e["herramientas"] else "redactar",
                            ["grafo", "redactar"])
    g.add_edge("grafo", "redactar")
    g.add_edge("redactar", END)
    return g.compile()


AGENTE = construir_agente()


def es_mordedura(pregunta):
    q = motor.normalizar(pregunta)
    return bool(re.search(r"\b(serpiente|culebra|vibora)", q) and re.search(r"\b(picadura|mordedura|mordi|pico\b)", q)
                and not re.search(r"\b(document|inventario|tradicional|registr)", q))


def plantas_nombradas(pregunta):
    """Plantas del catálogo cuyo nombre común aparece en la pregunta."""
    q = motor.normalizar(pregunta)
    return [p for p in motor.detectar_plantas(pregunta)
            if re.search(rf"(?<![a-z]){re.escape(motor.normalizar(p['comun']))}(?![a-z])", q)]


def garantizar_respuesta(r, pregunta):
    """Si preguntan por el uso de una planta con registros, nunca se responde que no hay información."""
    texto = r.get("respuesta", "")
    if texto and "no se encuentra registrada en el corpus" not in texto:
        return r
    if not re.search(r"para que|se usa|\busos?\b|sirve|utiliza", motor.normalizar(pregunta)):
        return r
    for planta in plantas_nombradas(pregunta):
        if usos.tiene_usos(planta):
            hechos = [h for h in usos.hechos_de_planta(planta) if fuente_grafo_disponible(h)]
            if not hechos:
                continue
            r.update(respuesta=usos.respuesta_desde_grafo(planta, hechos), error=None,
                     aviso="Se usó una respuesta alternativa del grafo porque la generación no estuvo disponible o no encontró información.",
                     hechos=hechos + [h for h in r.get("hechos", []) if h not in hechos])
            break
    return r


def respuesta_alternativa(pregunta, hechos, evidencia):
    """Conserva solo hechos botánicos atribuidos de plantas identificadas en la pregunta."""
    permitidas = {"TIENE_NOMBRE_CIENTIFICO": "Nombre científico registrado",
                  "PERTENECE_A_FAMILIA": "Familia botánica registrada",
                  "TIENE_NOMBRE_TSAFIQUI": "Nombre tsafiqui registrado"}
    propios = [h for p in plantas_nombradas(pregunta) for h in usos.hechos_de_planta(p)]
    elegidos = [h for h in propios if h in hechos and h["relacion"] in permitidas][:3]
    if elegidos:
        lineas = ["La documentación recuperada contiene estos datos botánicos:"]
        lineas.extend(f"- {permitidas[h['relacion']]}: {h['objeto']}. {graphrag.cita_grafo(h)}" for h in elegidos)
        lineas.append("Los usos tradicionales no demuestran eficacia clínica.")
        return "\n".join(lineas)
    if evidencia:
        fuentes = " ".join(motor.formato_cita(ev) for ev in evidencia[:2])
        return ("No pude confirmar una respuesta directa con la evidencia recuperada. "
                f"Puedes revisar estos fragmentos en «Ver detalle y consola»: {fuentes}")
    return motor.MENSAJE_SIN_EVIDENCIA


def completar_nombre_cientifico(pregunta, respuesta, evidencia):
    """Evita presentar un género como binomio si el fragmento muestra el nombre completo."""
    if not re.search(r"nombre\s+cientifico", motor.normalizar(pregunta)):
        return respuesta, False
    plantas = motor.detectar_plantas(pregunta)
    if len(plantas) != 1:
        return respuesta, False
    nombre = plantas[0]["cientifico"].strip()
    if not re.fullmatch(r"[A-Za-z]+ [a-z]+", nombre):
        return respuesta, False
    normal = lambda t: " ".join(motor.normalizar(t).split())
    texto_principal = re.sub(r"\[(?:Fuente|Grafo):[^\]]*\]", "", respuesta)
    if not re.search(rf"(?<![a-z]){re.escape(normal(nombre.split()[0]))}(?![a-z])", normal(texto_principal)):
        return ("No pude confirmar el nombre científico completo: la respuesta y el catálogo pueden diferir. "
                "Revisa las fuentes antes de identificar la planta."), False
    for ev in evidencia:
        if normal(nombre) in normal(ev["texto"]):
            return (f"El catálogo registra **{nombre}** y el fragmento recuperado menciona ese nombre. "
                    f"{motor.formato_cita(ev)}"), True
    return "No pude confirmar el nombre científico completo en los fragmentos recuperados.", False


def referencia_taxonomica(nombre):
    try:
        with open(os.path.join(RAIZ, "INTERFAZ", "taxonomia_revisada.json"), encoding="utf-8") as archivo:
            return json.load(archivo).get(nombre)
    except (OSError, ValueError):
        return None


def consulta_cientifica_directa(pregunta, k, plantas, solo_foco):
    """Responde con un fragmento literal para consultas simples de nombre científico."""
    q = motor.normalizar(pregunta)
    if not re.search(r"nombre\s+cientifico", q) or re.search(r"\b(y|ademas|tambien)\b", q):
        return None
    detectadas = motor.detectar_plantas(pregunta)
    elegidas = detectadas or plantas or []
    if len(elegidas) != 1:
        return None
    planta = elegidas[0]
    nombre = planta["cientifico"].strip()
    evidencia, traza = motor.recuperar(pregunta, k=k, plantas_foco=elegidas, solo_foco=solo_foco)
    normal = lambda t: " ".join(motor.normalizar(t).split())
    genero = normal(nombre.split()[0]) if nombre else ""
    nombres_grafo = [h["objeto"] for h in usos.hechos_de_planta(planta)
                     if h["relacion"] == "TIENE_NOMBRE_CIENTIFICO"]
    conflicto = any(n.split() and normal(n.split()[0]) != genero
                    and not normal(n.split()[0]).endswith("aceae") for n in nombres_grafo)
    cita = next((ev for ev in evidencia if normal(nombre) in normal(ev["texto"])), None)
    if not cita and not conflicto and re.fullmatch(r"[A-Za-z]+ [a-z]+", nombre):
        cita = motor.buscar_nombre_literal(nombre, planta["archivos"], traza["vector"])
        if not cita:
            generales = ["Plantas Medicinales y Gastronómicas - Centro Cultural UNI-SHU (Texto Plano) (1).pdf",
                         "Monografia_Etnobotanica_Plantas_Tradicionales_UNI_SHU_Tsachila.pdf"]
            cita = motor.buscar_nombre_literal(nombre, generales, traza["vector"])
        if cita:
            evidencia = ([cita] + [ev for ev in evidencia if ev["id_chunk"] != cita["id_chunk"]])[:k]
            traza["finales"] = evidencia
            traza["candidatos_foco"].append(cita)
    if not re.fullmatch(r"[A-Za-z]+ [a-z]+", nombre):
        externa = referencia_taxonomica(nombre.split()[0]) if nombre else None
        if externa:
            texto = (f"El catálogo indica el género **{nombre.split()[0]}**, de la familia **{externa['familia']}**. "
                     f"[Fuente: Plants of the World Online, Kew]({externa['url']})")
            aviso = "El catálogo no confirma una especie; la fuente externa describe el género, no la identidad local."
        else:
            texto = "No pude confirmar el nombre científico completo: el catálogo contiene un nombre incompleto o una familia. Revisa las fuentes."
            aviso = "El catálogo no registra un binomio completo para esta entrada."
    elif conflicto:
        externa = referencia_taxonomica(nombre)
        if externa:
            texto = (f"El catálogo propone **{nombre}**; el grafo registra otro nombre. "
                     f"[Fuente taxonómica para {nombre}: Kew]({externa['url']})")
            aviso = "La fuente externa confirma el taxón, pero no determina cuál corresponde al nombre común local."
        else:
            texto = "No pude confirmar el nombre científico completo: los registros del catálogo y del grafo pueden diferir. Revisa las fuentes."
            aviso = "Se detectó una posible discrepancia taxonómica."
    elif cita:
        texto = (f"El catálogo registra **{nombre}** y el fragmento recuperado menciona ese nombre. "
                 f"{motor.formato_cita(cita)}")
        aviso = "La coincidencia literal requiere comprobar la relación con la planta en la fuente."
    else:
        externa = referencia_taxonomica(nombre)
        if externa:
            texto = (f"El catálogo propone **{nombre}**. [Fuente taxonómica: Kew]({externa['url']})")
            aviso = "La fuente externa confirma el taxón, pero no su relación con el nombre común local."
        else:
            texto = "No pude confirmar el nombre científico completo en los fragmentos recuperados."
            aviso = "No se encontró el nombre completo en los fragmentos consultados."
    if "powo.science.kew.org" in texto:
        aviso += " El enlace externo no se incluye en el contador de coincidencias."
    total, verificadas, validas = motor.auditar_citas(texto, evidencia)
    return {"respuesta": texto, "error": None, "evidencia": evidencia, "hechos": [], "traza": traza,
            "herramientas": ["buscar_documentos"], "validas": validas, "total_citas": total,
            "verificadas": verificadas, "t_llm": 0.0, "aviso": aviso, "modo": "extraccion"}


def consulta_familia_directa(pregunta, k, plantas, solo_foco):
    q = motor.normalizar(pregunta)
    if not re.search(r"\bfamilia\b", q) or re.search(r"\b(y|ademas|tambien)\b", q):
        return None
    elegidas = motor.detectar_plantas(pregunta) or plantas or []
    if len(elegidas) != 1:
        return None
    planta = elegidas[0]
    evidencia, traza = motor.recuperar(pregunta, k=k, plantas_foco=elegidas, solo_foco=solo_foco)
    familias = sorted({h["objeto"].strip() for h in usos.hechos_de_planta(planta)
                       if h["relacion"] == "PERTENECE_A_FAMILIA" and h["objeto"].strip()})
    normal = lambda t: " ".join(motor.normalizar(t).split())
    cita = None
    if len(familias) == 1:
        familia = familias[0]
        cita = next((ev for ev in evidencia if normal(familia) in normal(ev["texto"])), None)
        if not cita:
            cita = motor.buscar_nombre_literal(familia, planta["archivos"], traza["vector"])
        if not cita:
            generales = ["Plantas Medicinales y Gastronómicas - Centro Cultural UNI-SHU (Texto Plano) (1).pdf",
                         "Monografia_Etnobotanica_Plantas_Tradicionales_UNI_SHU_Tsachila.pdf"]
            cita = motor.buscar_nombre_literal(familia, generales, traza["vector"])
    externa = None
    if len(familias) != 1 or not cita:
        externa = referencia_taxonomica(planta["cientifico"].strip())
    if externa:
        texto = (f"Si la planta corresponde a **{planta['cientifico']}**, Kew la clasifica en "
                 f"**{externa['familia']}**. [Fuente: Plants of the World Online, Kew]({externa['url']})")
        aviso = ("Esta fuente clasifica el nombre científico; no confirma por sí sola la identidad "
                 "del nombre común. Las citas externas no se incluyen en el contador de coincidencias.")
        if len(familias) > 1:
            aviso += " El grafo contiene familias discrepantes."
    elif cita:
        evidencia = ([cita] + [ev for ev in evidencia if ev["id_chunk"] != cita["id_chunk"]])[:k]
        traza["finales"] = evidencia
        if cita not in traza["candidatos_foco"]:
            traza["candidatos_foco"].append(cita)
        texto = f"El grafo registra **{familia}** y el fragmento recuperado menciona esa familia. {motor.formato_cita(cita)}"
        aviso = "La coincidencia literal requiere comprobar la relación con la planta en la fuente."
    elif len(familias) > 1:
        texto = "No pude confirmar la familia botánica: los registros del grafo difieren. Revisa las fuentes."
        aviso = "Se detectaron familias distintas para esta planta."
    else:
        texto = "No pude confirmar la familia botánica con los fragmentos recuperados."
        aviso = "No se encontró una familia única con apoyo documental."
    total, verificadas, validas = motor.auditar_citas(texto, evidencia)
    return {"respuesta": texto, "error": None, "evidencia": evidencia, "hechos": [], "traza": traza,
            "herramientas": ["buscar_documentos"], "validas": validas, "total_citas": total,
            "verificadas": verificadas, "t_llm": 0.0, "aviso": aviso, "modo": "extraccion"}


def responder(pregunta, api_key, k=4, plantas=None, solo_foco=False, previa=None, reescribir=True):
    """Ejecuta el agente y audita las citas. Devuelve el estado final."""
    preventiva = seguridad.respuesta_segura(pregunta)
    if preventiva:
        return {"respuesta": preventiva, "error": None, "evidencia": [], "hechos": [],
                "traza": None, "herramientas": [], "validas": set(), "total_citas": 0,
                "verificadas": 0, "t_llm": 0.0, "aviso": "Respuesta preventiva de salud."}
    directa = consulta_cientifica_directa(pregunta, k, plantas, solo_foco)
    if directa is not None:
        return directa
    directa = consulta_familia_directa(pregunta, k, plantas, solo_foco)
    if directa is not None:
        return directa
    r = AGENTE.invoke({"pregunta": pregunta, "previa": previa, "api_key": api_key, "k": k,
                       "plantas": plantas or [], "solo_foco": solo_foco, "reescribir": reescribir})
    if api_key:
        r = garantizar_respuesta(r, pregunta)
    if r.get("respuesta"):
        r["respuesta"], corregido = completar_nombre_cientifico(pregunta, r["respuesta"], r.get("evidencia", []))
        if corregido:
            r["aviso"] = "Se completó el nombre con un fragmento recuperado; verifica su pertinencia en la fuente."
    texto = r.get("respuesta", "")
    if texto:
        comprobacion = graphrag.verificar_citas(texto, r.get("evidencia", []), r.get("hechos", []))
        falta_cita = (not comprobacion["total"] and texto.strip() != motor.MENSAJE_SIN_EVIDENCIA
                      and not texto.startswith("No pude confirmar"))
        marcadores = len(re.findall(r"\[(?:Fuente|Grafo)\s*:", texto, flags=re.IGNORECASE))
        cita_desconocida = (comprobacion["verificadas"] != comprobacion["total"]
                            or marcadores != comprobacion["total"])
        if falta_cita or cita_desconocida or seguridad.respuesta_con_riesgo(texto):
            r["respuesta"] = respuesta_alternativa(pregunta, r.get("hechos", []), r.get("evidencia", []))
            r["aviso"] = ("La respuesta generada se ocultó porque sus citas no coincidían con la evidencia "
                          "o incluía afirmaciones de salud que requieren revisión profesional.")
    total, verificadas, validas = 0, 0, set()
    if r.get("respuesta"):
        total, verificadas, validas = motor.auditar_citas(r["respuesta"], r["evidencia"])
        citas_grafo = graphrag.verificar_citas(r["respuesta"], r["evidencia"], r.get("hechos", []))["grafo"]
        total += len(citas_grafo)
        verificadas += sum(ok for ok, _ in citas_grafo)
    if r.get("respuesta") and es_mordedura(pregunta) and "urgen" not in r["respuesta"].lower():
        r["respuesta"] += NOTA_SERPIENTE
    r.update(total_citas=total, verificadas=verificadas, validas=validas)
    return r


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    pregunta = " ".join(sys.argv[1:]) or "¿A qué familia pertenecen las plantas que se usan para la inflamación de la próstata?"
    r = responder(pregunta, os.environ.get("GROQ_API_KEY", ""))
    print("Herramientas:", r["herramientas"], "| hechos:", len(r.get("hechos", [])), "|", r.get("aviso", ""))
    print(r.get("respuesta") or r.get("error") or "(sin clave de Groq)")
    print(f"Citas verificadas: {r['verificadas']}/{r['total_citas']}")
