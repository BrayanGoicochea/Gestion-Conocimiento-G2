# -*- coding: utf-8 -*-
"""
HITO 10 - GraphRAG: grafo de conocimiento (Neo4j) + recuperacion vectorial (ChromaDB)

Idea
    El grafo (Hitos 6-8) sabe QUE relaciones existen (planta TRATA_A patologia, USA_PARTE, ...).
    Los vectores (Hito 9) traen el TEXTO original con fuente y pagina.
    GraphRAG usa el grafo para guiar la busqueda y entrega al modelo las dos evidencias.

Flujo
    pregunta
      1. detecta entidades del grafo mencionadas (plantas, patologias, partes...)
      2. expande esas entidades en Neo4j  -> hechos (sujeto, relacion, objeto, fuente)
      3. busca fragmentos en ChromaDB (Hito 9) con la pregunta y con cada planta hallada
      4. Groq (gpt-oss-120b) redacta citando [Fuente: archivo.pdf, Pág. X] (texto)
         y [Grafo: sujeto -RELACION-> objeto | archivo.pdf] (grafo)
      5. el codigo verifica ambos tipos de cita contra la evidencia entregada

Variables de entorno (nada de claves en el codigo)
    NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD, GROQ_API_KEY

Uso (desde la carpeta HITO 10, con el .venv activo)
    pip install neo4j groq
    python graphrag.py "¿Qué plantas se usan para la tos?"
    python graphrag.py "¿Qué plantas se usan para la tos?" --solo-evidencia
"""

import argparse
import importlib.util
import os
import re
import sys
import time
import unicodedata

DIRECTORIO_ACTUAL = os.path.dirname(os.path.abspath(__file__))
RUTA_HITO9 = os.path.join(DIRECTORIO_ACTUAL, "..", "HITO 9")
MODELO_GROQ = "openai/gpt-oss-120b"
TEMPERATURA = 0.1
MAX_TOKENS = 4096
TIMEOUT_GROQ = 45
K_FRAGMENTOS = 4
MAX_ENTIDADES = 6
MAX_HECHOS = 30
MAX_POR_RELACION = 2   # hechos por (planta, tipo de relacion)
MAX_POR_SUJETO = 8     # hechos por planta
MAX_PLANTAS_GUIA = 4

STOPWORDS = {
    "que", "cual", "cuales", "como", "para", "por", "con", "sin", "una", "uno", "unas", "unos",
    "los", "las", "del", "des", "sirve", "sirven", "usa", "usan", "usar", "uso", "usos", "hay",
    "planta", "plantas", "remedio", "remedios", "tratar", "trata", "puedo", "tomar", "pueblo",
    "esta", "este", "son", "ser", "cuando", "donde", "quien", "sobre", "entre",
}


# -------------------------------------------------------------
# Utilidades puras (se pueden probar sin Neo4j, Chroma ni Groq)
# -------------------------------------------------------------
def normalizar(texto: str) -> str:
    """Sin tildes, en minusculas y con espacios colapsados."""
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    # Guiones raros (‐ ‑ ‒ – — −) y espacios duros -> "-" y " ": el modelo a veces los escribe
    # distinto al nombre real del archivo, aunque se vean iguales.
    texto = re.sub("[‐‑‒–—―−]", "-", texto).replace(" ", " ")
    return re.sub(r"\s+", " ", texto).strip().casefold()


def detectar_entidades(pregunta: str, nombres: list[dict]) -> list[dict]:
    """
    Busca en la pregunta nodos del grafo. 'nombres' = [{"etiqueta": ..., "nombre": ...}].
    Coincide si el nombre completo aparece en la pregunta, o si una palabra clave de la
    pregunta es una palabra del nombre (p. ej. 'tos' encuentra 'tos seca').
    Las coincidencias del nombre completo van primero.
    """
    q = normalizar(pregunta)
    claves = {t for t in re.findall(r"[a-z0-9ñ]+", q) if len(t) >= 3 and t not in STOPWORDS}
    exactas, parciales, vistos = [], [], set()
    for nodo in nombres:
        nombre = nodo["nombre"]
        nn = normalizar(nombre)
        if len(nn) < 3 or nodo["etiqueta"] == "Concepto" or (nodo["etiqueta"], nn) in vistos:
            continue
        if re.search(rf"(?<!\w){re.escape(nn)}(?!\w)", q):
            exactas.append(nodo)
            vistos.add((nodo["etiqueta"], nn))
        elif claves & set(nn.split()):
            parciales.append(nodo)
            vistos.add((nodo["etiqueta"], nn))
    exactas.sort(key=lambda n: -len(n["nombre"]))
    # Si el nombre completo aparece en la pregunta, solo se usan esas entidades;
    # las parciales ("fiebre" -> "Fiebre amarilla") se usan unicamente si no hay exactas.
    return (exactas or parciales)[:MAX_ENTIDADES]


def formatear_hecho(h: dict) -> str:
    return f"{h['sujeto']} -{h['relacion']}-> {h['objeto']}"


def cita_grafo(h: dict) -> str:
    return f"[Grafo: {formatear_hecho(h)} | {h['fuente']}]"


def verificar_citas(respuesta: str, fragmentos: list[dict], hechos: list[dict]) -> dict:
    """Cada cita de texto debe coincidir en archivo y pagina; cada cita de grafo, con un hecho entregado."""
    validas_texto = {(normalizar(f["fuente"]), int(f["pagina"])) for f in fragmentos}
    validas_grafo = {normalizar(cita_grafo(h)) for h in hechos}
    texto, grafo = [], []
    for fuente, pag in re.findall(r"\[Fuente:\s*(.+?),\s*P[aá]g\.\s*(\d+)\s*\]", respuesta):
        texto.append(((normalizar(fuente), int(pag)) in validas_texto, f"[Fuente: {fuente}, Pág. {pag}]"))
    for contenido in re.findall(r"\[Grafo:\s*(.+?)\]", respuesta):
        literal = f"[Grafo: {contenido}]"
        grafo.append((normalizar(literal) in validas_grafo, literal))
    total = len(texto) + len(grafo)
    ok = sum(1 for v, _ in texto + grafo if v)
    return {"texto": texto, "grafo": grafo, "verificadas": ok, "total": total}


def construir_mensajes(pregunta: str, fragmentos: list[dict], hechos: list[dict]) -> list[dict]:
    reglas = (
        "Eres un redactor academico especializado en etnobotanica y en la medicina ancestral del pueblo Tsachila.\n"
        "REGLAS OBLIGATORIAS:\n"
        "1. Responde UNICAMENTE con la informacion de los HECHOS DEL GRAFO y los FRAGMENTOS dados.\n"
        "2. Cada dato de un fragmento termina con su cita tal cual aparece: [Fuente: archivo.pdf, Pág. X].\n"
        "3. Cada dato que venga de un hecho del grafo termina con su cita tal cual aparece: [Grafo: ... | archivo.pdf].\n"
        "4. Nunca inventes nombres de archivos, paginas, plantas ni preparaciones.\n"
        "5. Si no hay informacion suficiente, responde exactamente: "
        "\"Esta información no se encuentra registrada en el corpus documental consultado.\"\n"
        "6. Redacta en español, tono academico y claro, con vinetas breves.\n"
        "7. No sustituye la atencion medica ni la guia del Poné; mencionalo si la consulta trata un riesgo de salud."
    )
    bloque_grafo = "\n".join(f"- {formatear_hecho(h)}  Cita: {cita_grafo(h)}" for h in hechos) or "(sin hechos del grafo)"
    bloque_texto = "\n\n---\n\n".join(
        f"[Fragmento {i}] Cita obligatoria: [Fuente: {f['fuente']}, Pág. {f['pagina']}]\n{f['texto']}"
        for i, f in enumerate(fragmentos, 1)
    ) or "(sin fragmentos)"
    usuario = f"HECHOS DEL GRAFO:\n{bloque_grafo}\n\nFRAGMENTOS DEL CORPUS:\n{bloque_texto}\n\nPREGUNTA: {pregunta}"
    return [{"role": "system", "content": reglas}, {"role": "user", "content": usuario}]


# -------------------------------------------------------------
# Neo4j (grafo)
# -------------------------------------------------------------
def conectar_neo4j():
    from neo4j import GraphDatabase

    uri, usuario, clave = (os.environ.get(v) for v in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD"))
    if not (uri and usuario and clave):
        raise RuntimeError("Define NEO4J_URI, NEO4J_USERNAME y NEO4J_PASSWORD como variables de entorno.")
    driver = GraphDatabase.driver(uri, auth=(usuario, clave))
    driver.verify_connectivity()
    return driver


def cargar_nombres(driver) -> list[dict]:
    with driver.session() as s:
        filas = s.run("MATCH (n) WHERE n.nombre IS NOT NULL RETURN labels(n)[0] AS etiqueta, n.nombre AS nombre")
        return [{"etiqueta": f["etiqueta"], "nombre": f["nombre"]} for f in filas]


def expandir_entidades(driver, entidades: list[dict]) -> list[dict]:
    """Vecinos directos de cada entidad y, para las plantas halladas, sus usos (parte, preparacion, patologia)."""
    hechos, vistos = [], set()
    por_sujeto_relacion, por_sujeto = {}, {}

    def agregar(fila):
        h = {"sujeto": fila["s"], "relacion": fila["rel"], "objeto": fila["o"], "fuente": fila["fuente"] or "grafo"}
        clave = (h["sujeto"], h["relacion"], h["objeto"])
        if clave in vistos or len(hechos) >= MAX_HECHOS:
            return
        # Maximo por planta y relacion, para que una sola planta no llene todo el contexto.
        n_rel = por_sujeto_relacion.get((h["sujeto"], h["relacion"]), 0)
        n_suj = por_sujeto.get(h["sujeto"], 0)
        if n_rel >= MAX_POR_RELACION or n_suj >= MAX_POR_SUJETO:
            return
        por_sujeto_relacion[(h["sujeto"], h["relacion"])] = n_rel + 1
        por_sujeto[h["sujeto"]] = n_suj + 1
        vistos.add(clave)
        hechos.append(h)

    consulta_vecinos = (
        "MATCH (a {nombre: $n})-[r]-(b) "
        "RETURN CASE WHEN startNode(r) = a THEN a.nombre ELSE b.nombre END AS s, type(r) AS rel, "
        "CASE WHEN startNode(r) = a THEN b.nombre ELSE a.nombre END AS o, r.fuente AS fuente LIMIT 25"
    )
    consulta_usos = (
        "MATCH (p:Planta)-[r]->(x) WHERE p.nombre IN $plantas "
        "AND type(r) IN ['USA_PARTE','PREPARADO_COMO','TIENE_NOMBRE_TSAFIQUI','TIENE_NOMBRE_CIENTIFICO'] "
        "RETURN p.nombre AS s, type(r) AS rel, x.nombre AS o, r.fuente AS fuente LIMIT 40"
    )
    with driver.session() as s:
        for e in entidades:
            for fila in s.run(consulta_vecinos, n=e["nombre"]):
                agregar(fila)
        plantas = list(dict.fromkeys([h["sujeto"] for h in hechos if h["relacion"] == "TRATA_A"][:MAX_PLANTAS_GUIA]))
        if plantas:
            for fila in s.run(consulta_usos, plantas=plantas):
                agregar(fila)
    return hechos


# -------------------------------------------------------------
# ChromaDB (vectores) - reutiliza el recuperador del Hito 9
# -------------------------------------------------------------
def cargar_recuperador():
    ruta = os.path.join(RUTA_HITO9, "3_recuperador_semantico.py")
    if not os.path.exists(ruta):
        raise RuntimeError(f"No encuentro el recuperador del Hito 9 en: {ruta}")
    spec = importlib.util.spec_from_file_location("recuperador_h9", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def recuperar_guiado(recuperador, pregunta: str, hechos: list[dict], k: int = K_FRAGMENTOS) -> list[dict]:
    """Busqueda con la pregunta + una busqueda extra por cada planta que el grafo sugirio."""
    candidatos = list(recuperador.recuperar_evidencia(pregunta, k=k))
    plantas = list(dict.fromkeys(h["sujeto"] for h in hechos if h["relacion"] == "TRATA_A"))[:MAX_PLANTAS_GUIA]
    for planta in plantas:
        candidatos += recuperador.recuperar_evidencia(f"{planta} {pregunta}", k=2)
    unicos, vistos = [], set()
    for f in sorted(candidatos, key=lambda f: -f["score"]):
        if f["id_chunk"] not in vistos:
            vistos.add(f["id_chunk"])
            unicos.append(f)
    return unicos[: k + 2]


# -------------------------------------------------------------
# Groq (redaccion) y programa principal
# -------------------------------------------------------------
def redactar(mensajes: list[dict]) -> str:
    from groq import Groq

    clave = os.environ.get("GROQ_API_KEY")
    if not clave:
        raise RuntimeError("Define la variable de entorno GROQ_API_KEY.")
    cliente = Groq(api_key=clave, timeout=TIMEOUT_GROQ, max_retries=1)
    r = cliente.chat.completions.create(
        model=MODELO_GROQ, messages=mensajes, temperature=TEMPERATURA, max_completion_tokens=MAX_TOKENS
    )
    return (r.choices[0].message.content or "").strip()


def responder(pregunta: str, driver, nombres: list[dict], recuperador, solo_evidencia: bool = False) -> dict:
    t0 = time.time()
    entidades = detectar_entidades(pregunta, nombres)
    hechos = expandir_entidades(driver, entidades) if entidades else []
    t1 = time.time()
    fragmentos = recuperar_guiado(recuperador, pregunta, hechos)
    t2 = time.time()
    resultado = {"entidades": entidades, "hechos": hechos, "fragmentos": fragmentos,
                 "tiempos": {"grafo": t1 - t0, "vectores": t2 - t1}}
    if not solo_evidencia:
        t3 = time.time()
        texto = redactar(construir_mensajes(pregunta, fragmentos, hechos))
        resultado["respuesta"] = texto
        resultado["citas"] = verificar_citas(texto, fragmentos, hechos)
        resultado["tiempos"]["redaccion"] = time.time() - t3
    return resultado


def _imprimir(res: dict) -> None:
    print(f"\n[1] ENTIDADES DEL GRAFO: {', '.join(e['etiqueta'] + ':' + e['nombre'] for e in res['entidades']) or '(ninguna)'}")
    print(f"\n[2] HECHOS DEL GRAFO ({len(res['hechos'])})")
    for h in res["hechos"]:
        print(f"    {formatear_hecho(h)}   ({h['fuente']})")
    print(f"\n[3] FRAGMENTOS VECTORIALES ({len(res['fragmentos'])})")
    for f in res["fragmentos"]:
        print(f"    sim={f['score']:.3f}  [Fuente: {f['fuente']}, Pág. {f['pagina']}]")
    if "respuesta" in res:
        print(f"\n[4] RESPUESTA\n{res['respuesta']}")
        c = res["citas"]
        print(f"\n[5] CITAS VERIFICADAS: {c['verificadas']}/{c['total']}  "
              f"(texto {sum(v for v, _ in c['texto'])}/{len(c['texto'])}, grafo {sum(v for v, _ in c['grafo'])}/{len(c['grafo'])})")
        for valida, literal in c["texto"] + c["grafo"]:
            print(f"    {'OK ' if valida else 'NO '} {literal}")
    print("\nTiempos: " + ", ".join(f"{k} {v:.1f} s" for k, v in res["tiempos"].items()))


def main() -> None:
    from dotenv import load_dotenv
    load_dotenv()
    
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Hito 10: GraphRAG (Neo4j + ChromaDB + Groq)")
    ap.add_argument("pregunta", help="Pregunta en lenguaje natural")
    ap.add_argument("--solo-evidencia", action="store_true", help="No llama a Groq; muestra grafo y fragmentos")
    args = ap.parse_args()
    try:
        driver = conectar_neo4j()
        nombres = cargar_nombres(driver)
        print(f"-> Grafo conectado: {len(nombres)} nodos con nombre.")
        recuperador = cargar_recuperador()
        print("-> Cargando recuperador del Hito 9 (bge-m3 + ChromaDB)...")
        _imprimir(responder(args.pregunta, driver, nombres, recuperador, args.solo_evidencia))
    except Exception as error:  # mensaje claro en vez de traza larga
        print(f"\n[!] {type(error).__name__}: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
