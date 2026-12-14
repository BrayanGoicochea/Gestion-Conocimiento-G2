"""HITO 13 - Dashboard de indicadores (pop-up)."""
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
import statistics
from threading import Thread

import pandas as pd
import streamlit as st

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
for carpeta in ("HITO 11", "HITO 12"):
    sys.path.insert(0, os.path.join(RAIZ, carpeta))

import agente  # noqa: E402
import metricas  # noqa: E402

REGISTRO = os.path.join(AQUI, "registro_consultas.jsonl")
SISTEMA_METRICAS = "saberes-tsachila-v1"


def registrar_agregado(segundos, herramientas, citas, verificadas, hechos, aviso):
    """Agregado diario sin preguntas ni identificadores de usuarios, cuando Aura está disponible."""
    try:
        driver, _ = agente.grafo_conectado()
        with driver.session() as sesion:
            sesion.run(
                "MERGE (m:MetricaUso {sistema: $sistema, fecha: $fecha}) "
                "SET m.consultas = coalesce(m.consultas, 0) + 1, "
                "m.segundos = coalesce(m.segundos, 0.0) + $segundos, "
                "m.citas = coalesce(m.citas, 0) + $citas, "
                "m.coincidentes = coalesce(m.coincidentes, 0) + $coincidentes, "
                "m.intentos_grafo = coalesce(m.intentos_grafo, 0) + $intento, "
                "m.hechos_grafo = coalesce(m.hechos_grafo, 0) + $hechos, "
                "m.fallos_grafo = coalesce(m.fallos_grafo, 0) + $fallo",
                sistema=SISTEMA_METRICAS, fecha=datetime.now(timezone.utc).date().isoformat(),
                segundos=float(segundos), citas=int(citas), coincidentes=int(verificadas),
                intento=int("consultar_grafo" in herramientas), hechos=int(bool(hechos)),
                fallo=int("Neo4j no disponible" in aviso),
            ).consume()
        return True
    except Exception:
        return False


def agregados_persistentes():
    try:
        driver, _ = agente.grafo_conectado()
        with driver.session() as sesion:
            fila = sesion.run(
                "MATCH (m:MetricaUso {sistema: $sistema}) "
                "RETURN count(DISTINCT m.fecha) AS dias, coalesce(sum(m.consultas), 0) AS consultas, "
                "coalesce(sum(m.citas), 0) AS citas, coalesce(sum(m.coincidentes), 0) AS coincidentes, "
                "min(m.fecha) AS desde, max(m.fecha) AS hasta", sistema=SISTEMA_METRICAS,
            ).single()
            return dict(fila)
    except Exception:
        return None


def registrar(segundos, herramientas, citas, verificadas, hechos=None, aviso=""):
    """Guarda indicadores de cada consulta (no se guarda el texto de la pregunta)."""
    Thread(target=registrar_agregado, args=(segundos, herramientas, citas, verificadas, hechos, aviso),
           daemon=True).start()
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
        driver, _ = agente.grafo_conectado()
        with driver.session() as s:
            nodos = s.run("MATCH (n) WHERE NOT n:MetricaUso RETURN count(n) AS total").single()["total"]
            filas = s.run("MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS n")
            return nodos, {f["t"]: f["n"] for f in filas}, "Neo4j"
    except Exception:
        with open(os.path.join(RAIZ, "Archivos", "tripletas_extraidas.json"), encoding="utf-8") as f:
            t = json.load(f)
        nodos = {x["sujeto"] for x in t} | {x["objeto"] for x in t}
        return len(nodos), dict(Counter(x["relacion"].upper() for x in t)), "archivo de tripletas (Neo4j sin conexión)"


@st.dialog("📊 Dashboard de gestión del conocimiento", width="large")
def mostrar_dashboard(n_documentos, n_fragmentos):
    nodos, relaciones, origen = datos_grafo()
    q = consultas()
    citas = sum(x.get("citas", 0) for x in q)
    nuevos = [x for x in q if "grafo_hechos" in x]
    tiempos = sorted(x["segundos"] for x in q if isinstance(x.get("segundos"), (int, float)))
    tecnica, calidad, experiencia = st.tabs(["🔧 Estado técnico", "📚 Calidad", "👥 Experiencia"])
    with tecnica:
        st.caption("Estado de la instancia actual. El archivo local de consultas puede perderse al reiniciar.")
        c = st.columns(4)
        c[0].metric("Documentos indexados", f"{n_documentos:,}")
        c[1].metric("Fragmentos indexados", f"{n_fragmentos:,}")
        c[2].metric("Nodos del grafo", f"{nodos:,}")
        c[3].metric("Relaciones", f"{sum(relaciones.values()):,}")
        st.caption(f"Fuente del grafo: {origen}. Si procede del archivo, Neo4j no está disponible.")
        if relaciones:
            st.markdown("**Relaciones por tipo**")
            st.bar_chart(pd.Series(relaciones, name="relaciones"), horizontal=True)
        k = st.columns(3)
        k[0].metric("Consultas registradas", len(q))
        k[1].metric("Grafo aportó hechos", f"{sum(bool(x['grafo_hechos']) for x in nuevos)} / {len(nuevos)}" if nuevos else "—")
        k[2].metric("Fallos de grafo", f"{sum(bool(x.get('grafo_error')) for x in nuevos)} / {len(nuevos)}" if nuevos else "—")
        st.caption("Los registros antiguos se excluyen de los indicadores de grafo. Una consulta preventiva puede no solicitarlo.")
    with calidad:
        st.metric("Citas que coinciden con el contexto", f"{sum(x.get('verificadas', 0) for x in q)} / {citas}" if citas else "—")
        st.caption("Cuenta nombres y páginas o hechos recuperados. No comprueba el significado ni la eficacia clínica.")
        datos = metricas.cargar()
        if datos:
            st.markdown(f"**Evaluación histórica: {datos['evaluadas']} preguntas**")
            st.caption("Juez automático y referencias del mismo grafo. No es una evaluación independiente ni necesariamente corresponde a esta versión.")
            st.caption(f"Fecha: {datos.get('fecha_utc', 'no registrada')} · Versión: {datos.get('commit', 'no registrada')}")
            st.bar_chart(pd.Series({metricas.NOMBRES[k][0]: v for k, v in datos["promedios"].items()}, name="puntaje"), horizontal=True)
        else:
            st.info("No hay evaluación guardada.")
    with experiencia:
        persistente = agregados_persistentes()
        if persistente is not None and persistente["dias"]:
            st.metric("Consultas agregadas en Neo4j", persistente["consultas"])
            st.caption(f"Periodo UTC: {persistente['desde']} a {persistente['hasta']}. Solo contadores agregados; pueden faltar consultas si el grafo estaba desconectado.")
        else:
            st.caption("No hay agregados persistentes disponibles; las cifras siguientes son de esta instancia.")
        st.caption("Indicadores agregados y temporales; no se guarda el texto de las preguntas.")
        a, b, c = st.columns(3)
        a.metric("Consultas observadas", len(tiempos))
        b.metric("Tiempo mediano", f"{statistics.median(tiempos):.1f} s" if tiempos else "—")
        c.metric("Tiempo percentil 95", f"{tiempos[max(0, (95 * len(tiempos) + 99) // 100 - 1)]:.1f} s" if tiempos else "—")
        if q:
            fechas = [x.get("fecha", "")[:10] for x in q if x.get("fecha")]
            if fechas:
                st.caption(f"Periodo disponible: {min(fechas)} a {max(fechas)}. Datos de esta instancia.")
        st.info("La utilidad percibida y el abandono no se han medido. No se muestran porcentajes estimados.")
