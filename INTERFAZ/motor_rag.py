"""
Motor RAG de la interfaz (solo lectura sobre la base creada en HITO 9).

Hace lo mismo que HITO 9 / 3_recuperador_semantico.py y 4_interfaz_rag.py, pero devuelve además
una "traza" con cada paso interno (vector de la pregunta, candidatos de ChromaDB, filtrado,
prompt enviado al LLM) para poder mostrarlo en la interfaz.
"""
import os
import re
import json
import math
import time
import unicodedata
from functools import lru_cache

RAIZ = os.path.dirname(os.path.abspath(__file__))
RUTA_DB = os.path.abspath(os.path.join(RAIZ, "..", "HITO 9", "chroma_db_tsachila"))
RUTA_CATALOGO = os.path.join(RAIZ, "catalogo_plantas.json")

MODELO_EMBEDDINGS = "BAAI/bge-m3"
MODELO_LLM = "openai/gpt-oss-120b"
FACTOR_CANDIDATOS = 3  # se piden k*3 candidatos para poder descartar textos repetidos (PDFs duplicados)
MENSAJE_SIN_EVIDENCIA = "Esta información no se encuentra registrada en el corpus documental consultado."

PROMPT_SISTEMA = f"""Eres un Redactor Académico especializado en etnobotánica y en la medicina ancestral del pueblo Tsáchila (Santo Domingo de los Tsáchilas, Ecuador).

REGLAS OBLIGATORIAS:
1. Responde ÚNICAMENTE con la información contenida en los FRAGMENTOS proporcionados (o, cuando solo se te da una RESPUESTA ANTERIOR, con la información de esa respuesta). No uses conocimiento externo ni supongas datos.
2. Cada afirmación, planta, preparación, dosis o dolencia que menciones DEBE ir seguida inmediatamente de su cita con el formato exacto:
   [Fuente: archivo.pdf, Pág. X]
   Copia la cita tal como aparece en la cabecera del fragmento del que proviene la información. Usa una cita por corchete; si una idea proviene de dos fragmentos, escribe dos citas seguidas.
   Escribe siempre la cita con corchetes rectos [ ] (nunca con otros símbolos como 【 】 o paréntesis).
3. Nunca inventes nombres de archivos, números de página, plantas ni preparaciones. Usa el nombre de cada planta tal como aparece en el fragmento (nombre común y científico si están) y no confundas personas o cargos con plantas (por ejemplo, el Poné es el chamán, no una planta).
4. Si los fragmentos no contienen la respuesta, responde exactamente: "{MENSAJE_SIN_EVIDENCIA}"
   Si solo la contienen en parte, responde lo que esté respaldado y declara explícitamente qué parte no se encuentra registrada en el corpus.
   Esta regla NO aplica cuando el usuario solo pide cambiar la forma de una RESPUESTA ANTERIOR: en ese caso esa respuesta es la evidencia y debes reformularla.
5. Redacta en español, con tono académico y claro. Usa párrafos breves o viñetas.
6. Si la consulta trata una situación de riesgo para la salud (p. ej., mordedura de serpiente), termina recordando que la información es documental y no sustituye la atención médica profesional.
7. Si el MENSAJE ORIGINAL DEL USUARIO pide un formato o extensión (p. ej. "más resumido", "en una frase", "con viñetas", "explícalo fácil"), aplícalo a la respuesta a la PREGUNTA, manteniendo las citas obligatorias.
8. Si se incluye una RESPUESTA ANTERIOR (y no hay fragmentos), el usuario solo quiere cambiar su FORMA según el MENSAJE ORIGINAL. Usa únicamente los datos de esa respuesta, sin agregar nada nuevo. Si pide "más resumido", "más corto" o similar, la nueva respuesta debe ser CLARAMENTE más corta: agrupa los elementos parecidos en una sola viñeta y pon UNA sola cita al final de cada grupo cuando todos vengan de la misma fuente y página (en un resumen no repitas la misma cita en cada elemento); conserva solo lo esencial. Si pide "en una frase", escribe una sola frase corta con la cita de lo que menciones."""

# Tiempos máximos de espera a Groq (segundos). Por defecto el SDK espera 60 s y reintenta 2 veces
# (hasta ~3 minutos por llamada); con internet lento la aplicación parecía "colgada".
TIEMPO_REESCRITURA = 15
TIEMPO_REDACCION = 45
MAX_TOKENS_RESPUESTA = 2000
# Modelo pequeño y rápido para corregir la pregunta; si falla se usa MODELO_LLM.
# (llama-3.1-8b-instant se probó primero, pero no está disponible en la cuenta de Groq del equipo: error 404.)
MODELO_REESCRITURA = "openai/gpt-oss-20b"
TIPOS_MENSAJE = ("nueva", "seguimiento", "reformular")
MAX_TURNOS_CONTEXTO = 3        # cuántos turnos previos (pregunta + resumen de la respuesta) ve la corrección
PROMPT_REESCRITURA = """Eres un asistente que prepara consultas para buscar en documentos sobre plantas medicinales y cultura del pueblo Tsáchila.
Recibirás la CONVERSACIÓN PREVIA (puede estar vacía) y el MENSAJE NUEVO del usuario. Clasifica el mensaje y devuelve SOLO un JSON en una línea, sin texto adicional:
{"tipo": "nueva" | "seguimiento" | "reformular", "pregunta": "..."}

Tipos:
- "reformular": el usuario NO pide información nueva; solo quiere cambiar la FORMA de la respuesta anterior (más resumido, más corto, en una frase, con viñetas, explícalo fácil, tradúcelo, repítelo...). También lo es un mensaje que solo dice "resumen", "resumen porfas", "dame un resumen" o "versión corta" cuando ya hay una respuesta previa. En "pregunta" escribe la última pregunta de la conversación previa, tal como quedó.
- "seguimiento": hace una pregunta nueva que depende de la conversación ("¿y para los niños?", "¿y eso para qué sirve?", "cuéntame más del primero"). En "pregunta" escribe una pregunta completa y autónoma sobre ese tema.
- "nueva": no depende de la conversación. En "pregunta" escribe el mismo mensaje, bien escrito.

Reglas para "pregunta":
- Una sola pregunta clara, en español. Corrige la ortografía y el lenguaje coloquial ("toz" es "tos", "q" es "que") y quita saludos y relleno ("hola", "porfa").
- Si cuenta un síntoma o problema de salud ("tengo fiebre", "tengo fiebre ahora qué hago", "me duele la cabeza", "mi hijo tiene diarrea", "ayuda, tengo tos"), la pregunta DEBE tener esta forma: "¿Qué plantas o remedios se usan para <el síntoma>?". Usa el síntoma como tema; NUNCA uses frases como "qué hago", "qué debo hacer" o "ahora", porque no sirven para buscar en los documentos.
  Ejemplos: "tengo fiebre ahora qué hago" -> "¿Qué plantas o remedios se usan para la fiebre?" ; "me duele la cabeza, qué me recomiendas" -> "¿Qué plantas o remedios se usan para el dolor de cabeza?".
- NO agregues datos, pueblos, lugares ni condiciones que no estén en el mensaje o en la conversación previa (por ejemplo, no añadas "según la cultura Tsáchila" si el usuario no lo dijo).
- Mantén los nombres de plantas, lugares y personas tal como aparecen.
- Nunca pidas aclaraciones ni expliques lo que haces."""
PATRON_META = re.compile(r"(reescrib|proporcion\w+ (la|una) consulta|no (puedo|tengo)|lo siento|como (un )?(modelo|asistente)|aclaraci)", re.I)

PATRON_CITA = re.compile(r"[\[【]Fuente:\s*(.+?),\s*P[áa]g\.?\s*(\d+)\s*[\]】]")


# -------------------------------------------------------------
# Utilidades de texto y catálogo de plantas
# -------------------------------------------------------------
def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


_FORMATO = ("resum", "cort", "breve", "sintet", "acort", "simplif", "facil", "sencill", "simple", "vineta", "punto",
            "lista", "tabla", "frase", "oracion", "parrafo", "traduc", "ingles", "repit", "explica", "claro", "menos",
            "pocas", "palabras")
_RELLENO = {"porfa", "porfavor", "porfis", "favor", "por", "gracias", "hola", "homla", "ok", "oye", "oie", "un", "una", "el",
            "la", "lo", "los", "las", "me", "te", "dame", "dime", "hazme", "hazlo", "hazla", "haz", "puedes", "podrias",
            "ahora", "solo", "sola", "en", "mas", "muy", "a", "al", "de", "del", "tu", "su", "respuesta", "anterior",
            "eso", "esto", "esa", "pero", "y", "si", "quiero", "necesito", "que", "sea", "mejor", "algo", "bien", "version",
            "plis", "pls"}


def es_pedido_de_formato(texto):
    """
    True si el mensaje SOLO pide cambiar la forma de la respuesta anterior ("resumen porfas", "más corto", "en una frase",
    "tradúcelo al inglés") y no trae ningún tema propio. Es una regla local (sin IA): la IA pequeña que clasifica
    se confundía con "resumen" usado como sustantivo y lo trataba como una pregunta nueva.
    """
    tokens = re.findall(r"[a-z]+", normalizar(texto))
    if not tokens or len(tokens) > 8:
        return False
    es_formato = lambda t: any(t.startswith(f) for f in _FORMATO)
    es_relleno = lambda t: t in _RELLENO or t.startswith("porf")      # porfa, porfas, porfaa, porfavor...
    return any(es_formato(t) for t in tokens) and all(es_formato(t) or es_relleno(t) for t in tokens)


def nombre_legible(fuente):
    """'Achiote_Bixa_orellana_W4252131145.pdf' -> 'Achiote Bixa orellana'."""
    base = re.sub(r"\.pdf$", "", fuente, flags=re.I)
    base = re.sub(r"_W\d+$", "", base)
    return base.replace("_", " ").strip()


@lru_cache(maxsize=1)
def cargar_catalogo():
    with open(RUTA_CATALOGO, encoding="utf-8") as f:
        return json.load(f)


def detectar_plantas(pregunta):
    """Plantas del catálogo mencionadas en la pregunta (por nombre común, científico o género)."""
    q = " " + normalizar(pregunta) + " "
    coincidencias = []
    for planta in cargar_catalogo():
        nombres = {normalizar(planta["comun"])}
        cientifico = normalizar(planta["cientifico"]).replace("…", "").replace("(", " ").replace(")", " ")
        palabras = cientifico.split()
        if len(palabras) >= 2:
            nombres.add(" ".join(palabras[:2]))
        if palabras and len(palabras[0]) > 4:
            nombres.add(palabras[0])
        for n in nombres:
            if n and re.search(rf"(?<![a-z]){re.escape(n)}(?![a-z])", q):
                coincidencias.append((planta, n))
                break
    # Si "palma" y "palma real" aparecen, solo vale la más específica
    return [p for p, n in coincidencias
            if not any(n != m and n in m for _, m in coincidencias)]


# -------------------------------------------------------------
# Carga de recursos (una vez por proceso)
# -------------------------------------------------------------
@lru_cache(maxsize=1)
def cargar_recursos():
    if os.environ.get("MODO_NUBE") == "1":  # HITO 11: modelo comprimido e índice compacto
        import nube
        return nube.cargar_recursos()
    if not RUTA_DB.isascii():
        raise RuntimeError(
            f"La ruta de la base vectorial contiene tildes o caracteres especiales:\n{RUTA_DB}\n"
            "ChromaDB no puede abrir su índice en rutas así (Windows). Mueve el proyecto a una ruta "
            "sin tildes, por ejemplo C:\\Proyecto avance GESTION DE CONOCIMIENTO."
        )
    if not os.path.isdir(RUTA_DB):
        raise FileNotFoundError(f"No existe la base vectorial en: {RUTA_DB}. Ejecuta primero HITO 9 / 2_bge_chroma.py.")

    import chromadb
    from langchain_huggingface import HuggingFaceEmbeddings

    cliente = chromadb.PersistentClient(path=RUTA_DB)
    # Se usa la colección con más vectores (según el script que la creó puede llamarse distinto)
    coleccion = max(cliente.list_collections(), key=lambda c: c.count())
    embeddings = HuggingFaceEmbeddings(
        model_name=MODELO_EMBEDDINGS,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
    return coleccion, embeddings


def probar_conexion(api_key):
    """
    Hace una llamada mínima a cada modelo de Groq y devuelve cuánto tardó cada una.
    Sirve para comprobar, antes de exponer, que hay internet, que la clave funciona y que
    los tiempos máximos configurados (TIEMPO_REESCRITURA / TIEMPO_REDACCION) alcanzan.
    """
    from groq import Groq
    resultados = []
    for modelo, espera in ((MODELO_REESCRITURA, TIEMPO_REESCRITURA), (MODELO_LLM, TIEMPO_REDACCION)):
        cliente = Groq(api_key=api_key, timeout=espera, max_retries=0)
        t0 = time.time()
        try:
            extra = {"reasoning_effort": "low"} if modelo.startswith("openai/gpt-oss") else {}
            cliente.chat.completions.create(model=modelo, messages=[{"role": "user", "content": "Responde solo: ok"}],
                                            temperature=0, max_completion_tokens=200, **extra)
            resultados.append((modelo, True, time.time() - t0, espera, ""))
        except Exception as e:
            resultados.append((modelo, False, time.time() - t0, espera, str(e)[:120]))
    return resultados


def precalentar():
    """
    Hace una consulta de prueba al arrancar. La primera consulta real es lenta porque el modelo
    hace su primera inferencia y ChromaDB carga el índice en memoria; así esa espera ocurre antes
    de que alguien haga una pregunta (por ejemplo, antes de exponer).
    """
    import groq  # noqa: F401  (importarlo aquí evita que la primera pregunta pague ese costo)
    coleccion, embeddings = cargar_recursos()
    vector = embeddings.embed_query("calentamiento")
    coleccion.query(query_embeddings=[vector], n_results=1)


def estadisticas():
    coleccion, _ = cargar_recursos()
    return {"vectores": coleccion.count(), "coleccion": coleccion.name}


# -------------------------------------------------------------
# Reescritura de la pregunta (corrige ortografía y lenguaje coloquiales antes de buscar)
# -------------------------------------------------------------
def _texto_contexto(turnos, contexto):
    """Arma el texto de la conversación previa que ve la IA que corrige (pregunta + resumen de cada respuesta)."""
    if turnos:
        partes = []
        for i, t in enumerate(turnos, start=1):
            resumen = " ".join((t.get("respuesta") or "").split())[:300]
            partes.append(f"{i}. Pregunta: {t['pregunta']}\n   Respuesta (resumen): {resumen or '(sin respuesta)'}")
        return "\n".join(partes)
    return f"1. Pregunta: {contexto}" if contexto else "(ninguna)"


def _interpretar_salida(texto):
    """Devuelve (tipo, pregunta). Acepta el JSON pedido o, por compatibilidad, una pregunta en texto plano."""
    m = re.search(r"\{.*\}", texto, re.S)
    if m:
        try:
            datos = json.loads(m.group(0))
            tipo = str(datos.get("tipo", "nueva")).strip().lower()
            pregunta = " ".join(str(datos.get("pregunta", "")).split()).strip(' "«»')
            return (tipo if tipo in TIPOS_MENSAJE else "nueva"), pregunta
        except ValueError:
            pass
    return "nueva", " ".join(texto.split()).strip(' "«»')


def reescribir_pregunta(pregunta, api_key, cliente=None, contexto=None, turnos=None):
    """
    Devuelve (pregunta_para_buscar, info). Si algo falla, devuelve la pregunta original,
    de modo que la reescritura nunca impide responder.
      turnos  : últimos turnos de la conversación [{"pregunta", "respuesta"}] (para seguimientos como "más resumido")
      contexto: alternativa simple: solo la pregunta anterior (texto)
    info["tipo"] es "nueva", "seguimiento" o "reformular".
    """
    info = {"modelo": None, "segundos": 0.0, "cambio": False, "error": None, "tipo": "nueva",
            "contexto": (turnos[-1]["pregunta"] if turnos else contexto), "turnos": len(turnos or [])}
    if cliente is None:
        from groq import Groq
        cliente = Groq(api_key=api_key, timeout=TIEMPO_REESCRITURA, max_retries=0)
    mensaje = f"CONVERSACIÓN PREVIA (de la más antigua a la más reciente):\n{_texto_contexto(turnos, contexto)}\n\nMENSAJE NUEVO: {pregunta}"
    t0 = time.time()
    for modelo in (MODELO_REESCRITURA, MODELO_LLM):
        try:
            extra = {"reasoning_effort": "low"} if modelo.startswith("openai/gpt-oss") else {}
            r = cliente.chat.completions.create(
                model=modelo,
                messages=[{"role": "system", "content": PROMPT_REESCRITURA},
                          {"role": "user", "content": mensaje}],
                temperature=0, max_completion_tokens=800, **extra)  # los gpt-oss razonan antes de responder: margen amplio
            tipo, texto = _interpretar_salida(r.choices[0].message.content or "")
            if texto and PATRON_META.search(texto):
                info["error"] = f"descartada (no parece una pregunta): {texto[:80]}"
                continue
            if texto and len(texto) <= 300:
                info.update(modelo=modelo, segundos=time.time() - t0, cambio=texto != pregunta.strip(), error=None, tipo=tipo)
                return texto, info
            info["error"] = "respuesta vacía o demasiado larga"
        except Exception as e:  # modelo no disponible, sin red, límite de uso…
            info["error"] = str(e)[:160]
            # Si el problema es la red (tiempo agotado / sin conexión), probar otro modelo no ayuda: se sigue con la pregunta original
            if type(e).__name__ in ("APITimeoutError", "APIConnectionError"):
                break
    info["segundos"] = time.time() - t0
    return pregunta, info


# -------------------------------------------------------------
# Recuperación
# -------------------------------------------------------------
def _consultar(coleccion, vector, n, fuentes=None):
    consulta = dict(query_embeddings=[vector], n_results=max(1, n),
                    include=["documents", "metadatas", "distances"])
    if fuentes:
        consulta["where"] = {"fuente": {"$in": list(fuentes)}}
    r = coleccion.query(**consulta)
    salida = []
    for doc, meta, dist in zip(r["documents"][0], r["metadatas"][0], r["distances"][0]):
        salida.append({
            "texto": doc,
            "fuente": meta.get("fuente", "desconocido"),
            "pagina": int(meta.get("pagina", 0)),
            "id_chunk": int(meta.get("id_chunk", -1)),
            "distancia": round(float(dist), 4),
            # Vectores normalizados: ||a-b||^2 = 2 - 2cos(a,b)  =>  cos = 1 - distancia/2
            "score": round(1 - float(dist) / 2, 4),
        })
    return salida


def recuperar(pregunta, k=4, plantas_foco=None, solo_foco=False, pregunta_busqueda=None, reescritura=None):
    """
    Devuelve (evidencia, traza).
      plantas_foco     : plantas del catálogo a priorizar (detectadas en la pregunta o elegidas en la barra lateral)
      solo_foco        : si es True, solo se busca dentro de las fichas de esas plantas
      pregunta_busqueda: versión reescrita de la pregunta; si se da, es la que se vectoriza y busca
      reescritura      : info devuelta por reescribir_pregunta (solo para mostrar en la traza)
    """
    coleccion, embeddings = cargar_recursos()
    consulta = pregunta_busqueda or pregunta
    traza = {"pregunta": pregunta, "pregunta_busqueda": consulta, "reescritura": reescritura,
             "k": k, "coleccion": coleccion.name, "total_vectores": coleccion.count(),
             "modelo": MODELO_EMBEDDINGS, "plantas_foco": [p["comun"] for p in (plantas_foco or [])],
             "solo_foco": solo_foco}

    # 1) Vectorizar la pregunta
    t0 = time.time()
    vector = embeddings.embed_query(consulta)
    traza["t_vectorizar"] = time.time() - t0
    traza["dim"] = len(vector)
    traza["norma"] = round(math.sqrt(sum(x * x for x in vector)), 4)
    traza["vector"] = [float(x) for x in vector]

    # 2) Búsqueda en ChromaDB
    t0 = time.time()
    fuentes_foco = sorted({a for p in (plantas_foco or []) for a in p["archivos"]})
    if solo_foco and fuentes_foco:
        candidatos = _consultar(coleccion, vector, k * FACTOR_CANDIDATOS, fuentes_foco)
        for ev in candidatos:
            ev["origen"] = "ficha de la planta"
        candidatos_foco = []
    else:
        candidatos = _consultar(coleccion, vector, k * FACTOR_CANDIDATOS)
        for ev in candidatos:
            ev["origen"] = "búsqueda global"
        # Una búsqueda por planta, intercaladas, para que ninguna se quede sin lugar
        por_planta = [_consultar(coleccion, vector, k * 2, p["archivos"]) for p in (plantas_foco or [])]
        candidatos_foco = []
        for ronda in zip(*por_planta) if por_planta else []:
            candidatos_foco.extend(ronda)
        for ev in candidatos_foco:
            ev["origen"] = "ficha de la planta"
    traza["t_busqueda"] = time.time() - t0
    traza["candidatos_globales"] = candidatos
    traza["candidatos_foco"] = candidatos_foco
    traza["fuentes_foco"] = fuentes_foco

    # 3) Selección: descartar textos repetidos y, si hay planta, reservar la mitad de los lugares a su ficha
    vistos, finales, descartados = set(), [], []

    def agregar(ev):
        clave = " ".join(ev["texto"].split())
        if clave in vistos:
            descartados.append(ev)
            return
        vistos.add(clave)
        finales.append(ev)

    reservados = max(math.ceil(k / 2), len(plantas_foco or [])) if candidatos_foco else 0
    reservados = min(reservados, k)
    for ev in candidatos_foco:
        if len(finales) >= reservados:
            break
        agregar(ev)
    resto = sorted(candidatos + candidatos_foco, key=lambda e: e["score"], reverse=True)
    for ev in resto:
        if len(finales) >= k:
            break
        clave = " ".join(ev["texto"].split())
        if clave not in vistos:
            agregar(ev)
        elif ev not in descartados:
            descartados.append(ev)
    finales.sort(key=lambda e: e["score"], reverse=True)
    traza["descartados_repetidos"] = len(descartados)
    traza["ids_descartados"] = sorted({e["id_chunk"] for e in descartados})
    traza["finales"] = finales
    return finales, traza


# -------------------------------------------------------------
# Redacción con el LLM (Groq)
# -------------------------------------------------------------
def formato_cita(ev):
    return f"[Fuente: {ev['fuente']}, Pág. {ev['pagina']}]"


def construir_contexto(evidencia):
    bloques = []
    for i, ev in enumerate(evidencia, start=1):
        texto = " ".join(ev["texto"].split())
        bloques.append(f"[Fragmento {i}] Cita obligatoria: {formato_cita(ev)}\n{texto}")
    return "\n\n---\n\n".join(bloques)


def construir_mensaje_usuario(pregunta, evidencia, mensaje_original=None, respuesta_anterior=None, con_fragmentos=False):
    if respuesta_anterior:
        # Solo hay que cambiar la FORMA de una respuesta ya hecha: no se reenvían los fragmentos (ahorra tokens)
        texto = f"FRAGMENTOS RECUPERADOS DEL CORPUS:\n\n{construir_contexto(evidencia)}\n\n" if con_fragmentos else ""
        texto += f"PREGUNTA: {pregunta}"
        if mensaje_original and mensaje_original.strip() != pregunta.strip():
            texto += f"\n\nMENSAJE ORIGINAL DEL USUARIO: {mensaje_original}"
        texto += (f"\n\nRESPUESTA ANTERIOR ({len(respuesta_anterior)} caracteres), que el usuario quiere cambiar de forma:\n"
                  f"{respuesta_anterior[:6000]}")
        pedido = mensaje_original or ""
        if re.search(r"frase|oraci[oó]n|una l[ií]nea", pedido, re.I):
            texto += "\n\nFORMATO PEDIDO: UNA sola frase corta con lo principal (no enumeres todo) e incluye la cita de lo que menciones."
        elif re.search(r"resum|corto|breve|sintet|acort|menos|pocas palabras|brevemente", pedido, re.I):
            texto += ("\n\nFORMATO PEDIDO: resumen corto de MÁXIMO 4 viñetas (agrupa por fuente: una viñeta por fuente o grupo de elementos parecidos), "
                      f"con la cita de cada viñeta y como máximo {max(300, len(respuesta_anterior) // 2)} caracteres en total.")
        return texto
    texto = f"FRAGMENTOS RECUPERADOS DEL CORPUS:\n\n{construir_contexto(evidencia)}\n\nPREGUNTA: {pregunta}"
    if mensaje_original and mensaje_original.strip() != pregunta.strip():
        texto += f"\n\nMENSAJE ORIGINAL DEL USUARIO: {mensaje_original}"
    return texto


def redactar_respuesta(pregunta, evidencia, api_key, cliente=None, mensaje_original=None, respuesta_anterior=None, con_fragmentos=False):
    if cliente is None:
        from groq import Groq
        cliente = Groq(api_key=api_key, timeout=TIEMPO_REDACCION, max_retries=1)
    mensajes = [
        {"role": "system", "content": PROMPT_SISTEMA},
        {"role": "user", "content": construir_mensaje_usuario(pregunta, evidencia, mensaje_original, respuesta_anterior, con_fragmentos)},
    ]
    # Groq reserva al pedir: tokens de entrada + max_completion_tokens, y el plan gratuito permite ~8,000 por minuto.
    # Con 4,096 de salida bastaban 2 preguntas seguidas para recibir el error 429; con 2,000 caben más (la respuesta
    # real suele usar menos de 1,500, incluyendo el razonamiento del modelo).
    def pedir(esfuerzo=None):
        extra = {"reasoning_effort": esfuerzo} if esfuerzo else {}
        for intento in range(3):
            try:
                return cliente.chat.completions.create(model=MODELO_LLM, messages=mensajes, temperature=0.1,
                                                       max_completion_tokens=MAX_TOKENS_RESPUESTA, **extra)
            except Exception as e:
                # Límite por minuto alcanzado: Groq dice cuánto esperar; se espera y se reintenta (máx. 2 veces)
                if type(e).__name__ != "RateLimitError" or intento == 2:
                    raise
                time.sleep(min(_segundos_de_espera(e) + 1.0, 12.0))

    texto = (pedir().choices[0].message.content or "").strip()
    if not texto:
        # Los modelos gpt-oss "razonan" antes de responder; si el razonamiento agota el límite de tokens, la respuesta
        # llega vacía. Se reintenta con poco razonamiento en vez de mostrar un falso "sin evidencia".
        texto = (pedir("low").choices[0].message.content or "").strip()
    if not texto:
        raise RuntimeError("La IA no alcanzó a terminar la respuesta (se agotó su límite de longitud). Vuelve a intentarlo.")
    return texto


def _segundos_de_espera(error):
    """Lee de un error 429 de Groq cuánto hay que esperar ("Please try again in 570ms" / "1.5s")."""
    m = re.search(r"try again in (\d+(?:\.\d+)?)\s*(ms|s)\b", str(error))
    if not m:
        return 2.0
    valor = float(m.group(1))
    return valor / 1000 if m.group(2) == "ms" else valor


def clave_cita(fuente, pagina):
    """
    Clave para comparar una cita con una fuente recuperada. Ignora diferencias de FORMATO que el modelo
    puede introducir sin querer y que no se ven a simple vista (tilde descompuesta, espacio duro o doble,
    guion largo, mayúsculas, tilde omitida). El nombre del archivo y la PÁGINA siguen teniendo que coincidir:
    una fuente inventada o una página equivocada siguen sin verificarse.
    """
    texto = unicodedata.normalize("NFKC", fuente)           # espacio duro -> espacio normal, etc.
    texto = re.sub(r"[‐-―−]", "-", texto)    # guiones largos -> "-"
    texto = " ".join(normalizar(texto).split())             # minúsculas, sin tildes, un solo espacio
    return texto, int(pagina)


def auditar_citas(respuesta, evidencia):
    """Compara cada cita de la respuesta con las fuentes realmente recuperadas."""
    validas = {clave_cita(ev["fuente"], ev["pagina"]) for ev in evidencia}
    citas = [clave_cita(f, p) for f, p in PATRON_CITA.findall(respuesta)]
    verificadas = sum(1 for c in citas if c in validas)
    return len(citas), verificadas, validas


# -------------------------------------------------------------
# Flujo completo de una pregunta (lo usa la pantalla; se puede probar sin ella)
# -------------------------------------------------------------
def turnos_previos(historial, maximo=MAX_TURNOS_CONTEXTO):
    """Últimos turnos respondidos de la conversación: [{"pregunta", "respuesta"}] (la pregunta ya completa, no el texto crudo)."""
    turnos = []
    for i, msg in enumerate(historial):
        if msg.get("role") != "assistant" or not msg.get("content") or msg.get("sin_llm"):
            continue
        pregunta = (msg.get("traza") or {}).get("pregunta_busqueda") or (historial[i - 1]["content"] if i > 0 else "")
        turnos.append({"pregunta": pregunta, "respuesta": msg["content"]})
    return turnos[-maximo:]


def responder(pregunta, historial, k, solo_foco, api_key, reescribir=True, foco_nombre=None, cliente=None):
    """
    Resuelve una pregunta: corrige/clasifica el mensaje, busca (o reutiliza las fuentes de la respuesta anterior si el
    usuario solo pide cambiar su forma), redacta con citas y audita las citas. Devuelve el mensaje listo para mostrar.
      historial: mensajes anteriores de la conversación (sin la pregunta actual)
      cliente  : cliente de Groq (solo para pruebas)
    """
    consulta, info = pregunta, None
    turnos = turnos_previos(historial)
    if turnos and es_pedido_de_formato(pregunta):
        # Solo pide cambiar la forma ("resumen porfas"): se decide con una regla local, sin IA, y es más rápido
        consulta = turnos[-1]["pregunta"]
        info = {"modelo": "regla local (sin IA)", "segundos": 0.0, "cambio": True, "error": None, "tipo": "reformular",
                "contexto": consulta, "turnos": len(turnos)}
    elif api_key and reescribir:
        consulta, info = reescribir_pregunta(pregunta, api_key, cliente=cliente, turnos=turnos)
    if info and info.get("tipo") == "reformular" and turnos and not es_pedido_de_formato(pregunta):
        # La IA dijo "reformular", pero el mensaje no es solo un pedido de formato. Solo se acepta si la pregunta no cambió de
        # tema (la versión reescrita es la misma pregunta anterior) y el mensaje trae alguna palabra de formato ("menos", "corto"…).
        mismo_tema = normalizar(consulta).strip(" ¿?") == normalizar(turnos[-1]["pregunta"]).strip(" ¿?")
        hay_pista = any(t.startswith(f) for t in re.findall(r"[a-z]+", normalizar(pregunta)) for f in _FORMATO)
        if not (mismo_tema and hay_pista):
            info["tipo"] = "seguimiento"
            info["nota"] = "la IA propuso reformular, pero el mensaje trae un tema nuevo: se busca de nuevo"
    tipo = (info or {}).get("tipo", "nueva")

    previa = next((m for m in reversed(historial)
                   if m.get("role") == "assistant" and m.get("evidencia") and m.get("content")
                   and m["content"] != MENSAJE_SIN_EVIDENCIA and not m.get("sin_llm")), None)
    reutilizar = tipo == "reformular" and previa is not None

    if reutilizar:
        # El usuario pide cambiar la FORMA de la respuesta anterior: mismas fuentes, sin volver a buscar
        evidencia = previa["evidencia"]
        traza = dict(previa["traza"])
        traza.update(pregunta=pregunta, pregunta_busqueda=consulta, reescritura=info, reutilizada=True,
                     respuesta_anterior=previa["content"], t_vectorizar=0.0, t_busqueda=0.0)
    else:
        plantas = detectar_plantas(f"{pregunta} {consulta}")
        if foco_nombre and foco_nombre != "— Ninguna —":
            elegida = next((p for p in cargar_catalogo() if p["comun"] == foco_nombre), None)
            if elegida and elegida["comun"] not in [p["comun"] for p in plantas]:
                plantas.append(elegida)
        evidencia, traza = recuperar(pregunta, k=k, plantas_foco=plantas, solo_foco=solo_foco and bool(plantas),
                                     pregunta_busqueda=consulta, reescritura=info)

    msg = {"role": "assistant", "content": "", "evidencia": evidencia, "traza": traza, "validas": set(),
           "total_citas": 0, "verificadas": 0, "t_llm": 0.0, "sin_llm": False, "error": None}
    if not api_key:
        msg["sin_llm"] = True
    elif not evidencia:
        msg["content"] = MENSAJE_SIN_EVIDENCIA
    else:
        try:
            t0 = time.time()
            anterior = previa["content"] if reutilizar else None
            msg["content"] = redactar_respuesta(consulta, evidencia, api_key, cliente=cliente, mensaje_original=pregunta,
                                                respuesta_anterior=anterior) or MENSAJE_SIN_EVIDENCIA
            if reutilizar and msg["content"].strip() == MENSAJE_SIN_EVIDENCIA:
                # Red de seguridad: al reformular no puede ser "sin evidencia"; se reintenta dándole también los fragmentos
                msg["content"] = redactar_respuesta(consulta, evidencia, api_key, cliente=cliente, mensaje_original=pregunta,
                                                    respuesta_anterior=anterior, con_fragmentos=True) or MENSAJE_SIN_EVIDENCIA
            msg["t_llm"] = time.time() - t0
        except Exception as e:  # clave inválida, sin red, límite de uso…
            msg["error"] = str(e)
            msg["sin_llm"] = True
    if msg["content"]:
        msg["total_citas"], msg["verificadas"], msg["validas"] = auditar_citas(msg["content"], evidencia)
    return msg
