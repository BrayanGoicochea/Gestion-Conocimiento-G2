"""HITO 12 - Pop-up con las métricas de evaluación del agente."""
import json
import os
import glob

import streamlit as st

RESULTADOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultados.json")
# clave: (nombre, pregunta que responde, icono)
NOMBRES = {
    "faithfulness": ("Fidelidad estimada", "Respaldo del contexto según el juez automático.", "🔒"),
    "answer_relevancy": ("Relevancia de la respuesta", "¿Contesta lo que se le preguntó?", "🎯"),
    "context_precision": ("Precisión del contexto", "De lo que buscó, ¿cuánto servía?", "🔍"),
    "context_recall": ("Cobertura del contexto", "¿Encontró todo lo que necesitaba?", "🧺"),
}
SIN_DATO = "no se encuentra registrada"


def cargar():
    recientes = glob.glob(os.path.join(os.path.dirname(RESULTADOS), "evaluaciones", "resultados_*.json"))
    ruta = max(recientes, key=os.path.getmtime) if recientes else RESULTADOS
    if not os.path.exists(ruta):
        return None
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def nivel(v):
    """Semáforo: color y etiqueta según el puntaje."""
    if v >= 0.7:
        return "#059669", "#ecfdf5", "70 % o más"
    if v >= 0.4:
        return "#d97706", "#fffbeb", "40 a 69 %"
    return "#dc2626", "#fef2f2", "Menos de 40 %"


def tarjeta(clave, v):
    nombre, pregunta, icono = NOMBRES[clave]
    color, fondo, etiqueta = nivel(v)
    return (f'<div style="background:{fondo};border:1px solid {color}33;border-radius:14px;padding:14px;margin-bottom:12px">'
            f'<div style="font-weight:600;color:#111827">{icono} {nombre}</div>'
            f'<div style="font-size:2rem;font-weight:700;color:{color}">{v:.0%}</div>'
            f'<div style="background:#e5e7eb;border-radius:99px;height:8px">'
            f'<div style="width:{v:.0%};background:{color};height:8px;border-radius:99px"></div></div>'
            f'<div style="font-size:.8rem;font-weight:600;color:{color};margin-top:6px">● {etiqueta}</div>'
            f'<div style="font-size:.85rem;color:#4b5563">{pregunta}</div></div>')


def indicadores(detalle):
    """Indicadores extra calculados sobre las mismas respuestas evaluadas."""
    n = len(detalle)
    respondidas = sum(SIN_DATO not in x["respuesta"] for x in detalle)
    con_cita = sum("[Fuente:" in x["respuesta"] or "[Grafo:" in x["respuesta"] for x in detalle)
    con_grafo = sum("consultar_grafo" in x["herramientas"] for x in detalle)
    return [("Preguntas respondidas", respondidas, n), ("Respuestas con cita", con_cita, n),
            ("Grafo solicitado", con_grafo, n)]


@st.dialog("📏 ¿Qué tan bien responde el agente?", width="large")
def mostrar_metricas():
    datos = cargar()
    if not datos or not datos.get("detalle"):
        st.info("Aún no hay resultados. Ejecuta HITO 12 / evaluar.py.")
        return
    st.caption("Evaluación histórica con juez automático y referencias derivadas del grafo. No demuestra eficacia clínica; versión y fecha pueden no estar disponibles.")
    st.caption("Los rangos de color son orientativos y no constituyen una certificación de calidad.")
    st.caption(f"Fecha: {datos.get('fecha_utc', 'no registrada')} · Commit: {datos.get('commit', 'no registrado')} · Juez: {datos.get('juez', 'no registrado')}")
    detalle = datos["detalle"]
    st.caption(f"Se le hicieron {datos['evaluadas']} preguntas y se calificó cada respuesta de 0 % a 100 %.  "
               "🟢 70 % o más · 🟠 40 a 69 % · 🔴 menos de 40 %")
    resumen, ejemplo, tabla = st.tabs(["📊 Resumen", "💡 Ver un ejemplo", "📋 Tabla"])

    with resumen:
        columnas = st.columns(2)
        for i, clave in enumerate(NOMBRES):
            columnas[i % 2].markdown(tarjeta(clave, datos["promedios"][clave]), unsafe_allow_html=True)
        for columna, (nombre, cuantas, total) in zip(st.columns(3), indicadores(detalle)):
            columna.metric(nombre, f"{cuantas} de {total}")

    with ejemplo:
        item = st.selectbox("Elige una de las preguntas evaluadas", detalle,
                            format_func=lambda x: f"{x['id']}. {x['pregunta']}")
        st.markdown("**✅ Lo que se esperaba**")
        st.success(item["referencia"])
        st.markdown("**🤖 Lo que respondió el agente**")
        st.container(border=True).markdown(item["respuesta"])
        st.markdown("**📝 Su calificación**")
        for columna, clave in zip(st.columns(4), NOMBRES):
            columna.metric(NOMBRES[clave][0], f"{item[clave]:.0%}")

    with tabla:
        st.table([{"Métrica": nombre, "Puntaje": f"{datos['promedios'][clave]:.2f}", "Qué mide": pregunta}
                  for clave, (nombre, pregunta, _) in NOMBRES.items()])
        st.caption(f"Definiciones de RAGAS, con {datos['juez']} como juez.")
