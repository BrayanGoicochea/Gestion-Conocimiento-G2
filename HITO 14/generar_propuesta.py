"""HITO 14 - Genera el borrador de la propuesta PROCIENCIA (Word).

Los campos [COMPLETAR] dependen del equipo y de las bases 2027-02.
"""
import json
import os

from docx import Document

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)

with open(os.path.join(RAIZ, "Archivos", "tripletas_extraidas.json"), encoding="utf-8") as f:
    N_TRIPLETAS = len(json.load(f))

SECCIONES = [
    ("Datos generales", [
        "Concurso: Proyectos de Desarrollo Tecnológico 2027-02 (PROCIENCIA).",
        "Título: Saberes Tsáchila: agente con GraphRAG para preservar y consultar el conocimiento etnobotánico del pueblo Tsáchila.",
        "Entidad ejecutora: Universidad Nacional Mayor de San Marcos, Facultad de Ingeniería de Sistemas e Informática.",
        "Duración: 18 meses. Monto solicitado: [COMPLETAR según las bases]."]),
    ("Resumen", [
        "El conocimiento etnobotánico del pueblo Tsáchila está disperso en documentos y en la memoria de pocos portadores, "
        "con riesgo de perderse. El proyecto cuenta con un prototipo (TRL 4) que procesa los documentos, organiza sus "
        "relaciones en una ontología y un grafo de conocimiento, y responde preguntas mediante un agente que cita sus "
        "fuentes. Se propone validarlo con usuarios en una organización real hasta TRL 6."]),
    ("Problema", [
        "La información sobre plantas, usos y preparaciones no está integrada ni es fácil de consultar, y los asistentes "
        "de IA genéricos responden sin fuentes verificables y pueden atribuir saberes a pueblos que no corresponden."]),
    ("Objetivo general", [
        "Validar en un entorno real un sistema de gestión del conocimiento que preserve y haga consultable el saber "
        "etnobotánico Tsáchila con fuentes verificables."]),
    ("Objetivos específicos", [
        "1. Ampliar y depurar el corpus y el grafo junto con representantes de la comunidad.",
        "2. Validar la ontología y las relaciones con especialistas en botánica y portadores de saberes.",
        "3. Mejorar la fidelidad y la cobertura de las respuestas del agente.",
        "4. Probar el sistema con usuarios de una organización colaboradora y medir su utilidad."]),
    ("Estado actual del prototipo (TRL 4)", [
        "Más de 200 documentos PDF procesados y 24 498 fragmentos indexados con el modelo BAAI/bge-m3.",
        f"{N_TRIPLETAS} relaciones extraídas y cargadas en un grafo Neo4j, cada una con su fuente.",
        "Ontología OWL, agente con herramientas (LangGraph), métricas de evaluación y dashboard de indicadores."]),
    ("Metodología", [
        "Fase 1 (meses 1-4): consentimiento, acuerdos con la comunidad y curaduría del corpus.",
        "Fase 2 (meses 5-9): mejora de la extracción, la ontología y el grafo.",
        "Fase 3 (meses 10-14): despliegue piloto y evaluación con usuarios y expertos (TRL 5).",
        "Fase 4 (meses 15-18): validación en la organización colaboradora y transferencia (TRL 6)."]),
    ("Resultados esperados e indicadores", [
        "Sistema validado en TRL 6, grafo curado, informe de validación y una publicación científica.",
        "Indicadores: fidelidad y cobertura de contexto, porcentaje de citas verificadas, relaciones validadas por "
        "expertos y satisfacción de los usuarios."]),
    ("Impacto", [
        "Contribuye a preservar el patrimonio cultural inmaterial, apoya la educación intercultural y aporta un método "
        "reutilizable para otros pueblos originarios."]),
    ("Plan de gestión de datos", [
        "Los saberes pertenecen a la comunidad: se requiere consentimiento previo, libre e informado y reconocimiento de la fuente.",
        "Se respeta la Ley 29733 de protección de datos personales y las licencias de cada documento.",
        "El sistema es informativo: no diagnostica ni recomienda tratamientos."]),
    ("Equipo", [
        "Coinvestigador 1: [COMPLETAR]", "Coinvestigador 2: [COMPLETAR]", "Tesista de posgrado: [COMPLETAR]",
        "Gestor tecnológico: [COMPLETAR]", "Gestor de proyectos: [COMPLETAR]",
        "Asistentes de investigación (estudiantes): [COMPLETAR]"]),
    ("Presupuesto referencial", [
        "Recursos humanos 55 %, equipos y servicios en la nube 20 %, trabajo de campo y comunidad 15 %, "
        "difusión y gastos de gestión 10 %. Montos: [COMPLETAR según las bases]."]),
    ("Anexos por adjuntar", [
        "CV del equipo, cartas de compromiso, declaraciones juradas y video de hasta cinco minutos."]),
]

documento = Document()
documento.add_heading("Propuesta de proyecto de desarrollo tecnológico", 0)
for titulo, parrafos in SECCIONES:
    documento.add_heading(titulo, 1)
    for parrafo in parrafos:
        documento.add_paragraph(parrafo)
destino = os.path.join(AQUI, "Propuesta_PROCIENCIA.docx")
documento.save(destino)
print(destino)
