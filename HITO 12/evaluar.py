"""HITO 12 - Evaluación del agente con 30 preguntas y 4 métricas (definiciones de RAGAS).

Las respuestas de referencia salen de las tripletas del proyecto; un LLM actúa de juez.
Uso: python evaluar.py   (reanudable: conserva las preguntas ya evaluadas)
"""
import json
import hashlib
import subprocess
from datetime import datetime, timezone
import os
import sys
from collections import defaultdict

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(RAIZ, "HITO 11"))

import agente  # noqa: E402

TRIPLETAS = os.path.join(RAIZ, "Archivos", "tripletas_extraidas.json")
PREGUNTAS = os.path.join(AQUI, "preguntas_30.json")
RESULTADOS = os.path.join(AQUI, "resultados.json")
METRICAS = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
MODELO_JUEZ = "openai/gpt-oss-20b"


def generar_preguntas():
    with open(TRIPLETAS, encoding="utf-8") as f:
        tripletas = json.load(f)
    directas, inversas, familias = defaultdict(list), defaultdict(list), {}
    for t in tripletas:
        s, r, o = t["sujeto"].strip(), t["relacion"].strip(), t["objeto"].strip()
        if o not in directas[r, s]:
            directas[r, s].append(o)
        if r == "trata_a" and s not in inversas[o.lower()]:
            inversas[o.lower()].append(s)
        if r == "pertenece_a_familia":
            familias[s] = o

    preguntas = []

    def de_relacion(relacion, cuantas, plantilla):
        sujetos = [s for r, s in directas if r == relacion]
        paso = max(1, len(sujetos) // cuantas)
        for s in sujetos[::paso][:cuantas]:
            preguntas.append({"pregunta": plantilla.format(s), "referencia": f"{s}: {', '.join(directas[relacion, s])}"})

    de_relacion("nombre_cientifico", 8, "¿Cuál es el nombre científico de la planta {}?")
    de_relacion("pertenece_a_familia", 7, "¿A qué familia botánica pertenece {}?")
    de_relacion("usa_parte", 4, "¿Qué parte de la planta {} se utiliza?")
    de_relacion("nombre_tsafiqui", 3, "¿Cuál es el nombre tsafiqui de {}?")
    dolencias = sorted(inversas, key=lambda d: -len(inversas[d]))
    for d in dolencias[:6]:
        preguntas.append({"pregunta": f"¿Qué plantas se registran para {d}?",
                          "referencia": ", ".join(inversas[d])})
    multisalto = [d for d in dolencias if any(p in familias for p in inversas[d])][:2]
    for d in multisalto:
        preguntas.append({"pregunta": f"¿A qué familia pertenecen las plantas que se registran para {d}?",
                          "referencia": ", ".join(f"{p}: {familias[p]}" for p in inversas[d] if p in familias)})
    return [dict(p, id=i + 1) for i, p in enumerate(preguntas[:30])]


def juzgar(api_key, item, r):
    contexto = "\n".join(agente.graphrag.formatear_hecho(h) for h in r.get("hechos", [])[:30])
    contexto += "\n" + "\n".join(f"[{i}] {' '.join(e['texto'].split())[:700]}" for i, e in enumerate(r["evidencia"], 1))
    instruccion = (
        "Evalúa un sistema RAG con las definiciones de RAGAS. Devuelve SOLO JSON con números entre 0 y 1: "
        "faithfulness (proporción de afirmaciones de la respuesta respaldadas por el contexto), "
        "answer_relevancy (cuánto la respuesta contesta la pregunta), "
        "context_precision (proporción del contexto recuperado que es útil para la pregunta), "
        "context_recall (proporción de la referencia que aparece en el contexto). "
        'Formato: {"faithfulness":0,"answer_relevancy":0,"context_precision":0,"context_recall":0}')
    salida = agente.cliente_groq(api_key).chat.completions.create(
        model=MODELO_JUEZ, temperature=0, max_completion_tokens=1500, reasoning_effort="low",
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": instruccion},
                  {"role": "user", "content": f"PREGUNTA: {item['pregunta']}\nREFERENCIA: {item['referencia']}\n"
                                              f"RESPUESTA: {r['respuesta']}\nCONTEXTO:\n{contexto}"}])
    notas = json.loads(salida.choices[0].message.content)
    return {m: min(1.0, max(0.0, float(notas[m]))) for m in METRICAS}


def guardar(ruta, datos):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        sys.exit("Falta GROQ_API_KEY en el archivo .env de la raíz.")
    agente.grafo_conectado()  # sin grafo la evaluación no sería representativa
    preguntas = generar_preguntas()
    huella = hashlib.sha256(json.dumps(preguntas, ensure_ascii=False, sort_keys=True).encode("utf8")).hexdigest()
    def huella_archivo(ruta):
        h = hashlib.sha256()
        with open(ruta, "rb") as archivo:
            for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
                h.update(bloque)
        return h.hexdigest()
    huella_corpus = huella_archivo(os.path.join(RAIZ, "HITO 9", "chunks_tsachila.jsonl"))
    huella_indice = huella_archivo(os.path.join(RAIZ, "HITO 11", "vectores_f16.npz"))
    huella_grafo = huella_archivo(TRIPLETAS)
    codigo = hashlib.sha256()
    for ruta in ("HITO 10/graphrag.py", "HITO 11/agente.py", "HITO 11/usos.py", "HITO 11/seguridad.py",
                 "INTERFAZ/motor_rag.py", "INTERFAZ/catalogo_plantas.json"):
        codigo.update(huella_archivo(os.path.join(RAIZ, ruta)).encode("ascii"))
    huella_codigo = codigo.hexdigest()
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=RAIZ, text=True).strip()
    except (OSError, subprocess.SubprocessError):
        commit = "desconocido"
    identidad = hashlib.sha256((huella + huella_corpus + huella_indice + huella_grafo + huella_codigo
                               + MODELO_JUEZ + agente.motor.MODELO_LLM).encode("utf-8")).hexdigest()
    carpeta = os.path.join(AQUI, "evaluaciones")
    os.makedirs(carpeta, exist_ok=True)
    salida = os.path.join(carpeta, f"resultados_{identidad[:16]}.json")
    hechas = {}
    if os.path.exists(salida):
        with open(salida, encoding="utf-8") as f:
            anterior = json.load(f)
            if anterior.get("identidad_evaluacion") == identidad:
                hechas = {x["id"]: x for x in anterior["detalle"]}
            else:
                sys.exit("El archivo de evaluación no corresponde a esta configuración; no se sobrescribió.")
    guardar(os.path.join(carpeta, f"preguntas_{identidad[:16]}.json"), preguntas)
    for item in preguntas:
        if item["id"] in hechas:
            continue
        r = agente.responder(item["pregunta"], api_key)
        if r.get("error"):
            sys.exit(f"Groq se detuvo en la pregunta {item['id']}: {r['error']}. Vuelve a ejecutar más tarde.")
        hechas[item["id"]] = dict(item, respuesta=r["respuesta"], herramientas=r["herramientas"],
                                  **juzgar(api_key, item, r))
        detalle = [hechas[i] for i in sorted(hechas)]
        guardar(salida, {"evaluadas": len(detalle), "juez": MODELO_JUEZ, "identidad_evaluacion": identidad,
                         "huella_preguntas": huella, "huella_corpus": huella_corpus, "huella_indice": huella_indice,
                         "huella_grafo_archivo": huella_grafo, "huella_codigo": huella_codigo,
                         "modelo_redaccion": agente.motor.MODELO_LLM, "modelo_embeddings": agente.motor.MODELO_EMBEDDINGS,
                         "nota_grafo": "El estado remoto de Neo4j puede diferir del archivo de tripletas.",
                         "commit": commit, "fecha_utc": datetime.now(timezone.utc).isoformat(), "detalle": detalle,
                             "promedios": {m: round(sum(x[m] for x in detalle) / len(detalle), 3) for m in METRICAS}})
        print(f"{item['id']:>2}/30  " + "  ".join(f"{m[:12]}={hechas[item['id']][m]:.2f}" for m in METRICAS), flush=True)


if __name__ == "__main__":
    main()
