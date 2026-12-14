"""HITO 13 - Dashboard de indicadores (pop-up)."""
import json
import os
import sys
from collections import Counter
from datetime import datetime
import statistics

import pandas as pd
import streamlit as st

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
for carpeta in ("HITO 11", "HITO 12"):
    sys.path.insert(0, os.path.join(RAIZ, carpeta))

import agente  # noqa: E402
import metricas  # noqa: E402

REGISTRO = os.path.join(AQUI, "registro_consultas.jsonl")


def registrar(segundos, herramientas, citas, verificadas, hechos=None, aviso=""):
    """Guarda indicadores de cada consulta (no se guarda el texto de la pregunta)."""
    try:
        with open(REGISTRO, "a", encoding="utf-8") as f:
            f.write(json.dumps({"fecha": datetime.now().isoformat(timespec="seconds"), "segundos": round(segundos, 1),
                                "grafo_intento": "consultar_grafo" in herramientas, "grafo_hechos": bool(hechos), "grafo_error": "Neo4j no disponible" in aviso, "citas": citas,
                                "verificadas": verificadas}) + "\n")
    except OSError:
        pass  # La telemetría no debe impedir que se entregue la respuesta.


def consultas():
    if not os.path.exists(REGISTRO):
        return []
    with open(REGISTRO, encoding="utf-8") as f:
        return [json.loads(linea) for linea in f if linea.strip()]


@st.cache_data(ttl=300, show_spinner=False)
def datos_grafo():
    """Nodos y relaciones por tipo desde Neo4j; si no responde, desde las tripletas."""
    try:
        driver, nombres = agente.grafo_conectado()
        with driver.session() as s:
            filas = s.run("MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS n")
            return len(nombres), {f["t"]: f["n"] for f in filas}, "Neo4j"
    except Exception:
        with open(os.path.join(RAIZ, "Archivos", "tripletas_extraidas.json"), encoding="utf-8") as f:
            t = json.load(f)
        nodos = {x["sujeto"] for x in t} | {x["objeto"] for x in t}
        return len(nodos), dict(Counter(x["relacion"].upper() for x in t)), "archivo de tripletas (Neo4j sin conexión)"


@st.dialog("📊 Dashboard de gestión del conocimiento", width="large")
def mostrar_dashboard(n_documentos, n_fragmentos):
    nodos, relaciones, origen = datos_grafo()
    c = st.columns(4)
    c[0].metric("Documentos", f"{n_documentos:,}")
    c[1].metric("Fragmentos", f"{n_fragmentos:,}")
    c[2].metric("Nodos del grafo", f"{nodos:,}")
    c[3].metric("Relaciones", f"{sum(relaciones.values()):,}")

    st.markdown("**Estado técnico y contenido**")
    st.markdown("**Conocimiento por tipo de relación**")
    st.bar_chart(pd.Series(relaciones, name="relaciones"), horizontal=True)
    st.caption(f"Fuente del grafo: {origen}.")

    st.markdown("**Uso del agente**")
    st.caption("Datos locales y temporales de esta instancia; pueden perderse al reiniciar. No se guarda el texto de las preguntas.")
    q = consultas()
    citas = sum(x["citas"] for x in q)
    u = st.columns(4)
    u[0].metric("Consultas", len(q))
    u[1].metric("Tiempo medio", f"{sum(x['segundos'] for x in q) / len(q):.1f} s" if q else "—")
    nuevos = [x for x in q if "grafo_hechos" in x]
    u[2].metric("Grafo aportó hechos", f"{sum(x['grafo_hechos'] for x in nuevos)} / {len(nuevos)}" if nuevos else "—")
    u[3].metric("Citas coincidentes", f"{sum(x['verificadas'] for x in q) / citas:.0%}" if citas else "—")

    tiempos = sorted(x["segundos"] for x in q if isinstance(x.get("segundos"), (int, float)))
    if tiempos:
        latencia = st.columns(2)
        latencia[0].metric("Mediana de respuesta", f"{statistics.median(tiempos):.1f} s")
        latencia[1].metric("Percentil 95 de respuesta", f"{tiempos[max(0, (95 * len(tiempos) + 99) // 100 - 1)]:.1f} s")
        st.caption(f"Tiempos completos de {len(tiempos)} consultas registradas en esta instancia.")

    st.caption("Coincidencia identifica fuente y página en el contexto; no verifica el contenido ni la eficacia clínica. Los registros antiguos se excluyen del indicador del grafo.")
    datos = metricas.cargar()
    if datos:
        st.markdown(f"**Evaluación histórica** ({datos['evaluadas']} preguntas)")
        st.caption("Evaluación guardada con juez automático y referencias del grafo; puede no corresponder a la versión actual.")
        st.bar_chart(pd.Series({metricas.NOMBRES[k][0]: v for k, v in datos["promedios"].items()}, name="puntaje"),
                     horizontal=True)
