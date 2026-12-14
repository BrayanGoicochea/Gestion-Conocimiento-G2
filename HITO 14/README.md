# Sistema integrado (Hitos 11 a 14)

| Carpeta | Qué contiene | Cómo se usa |
|---|---|---|
| HITO 11 | Agente con herramientas (LangGraph: documentos + grafo Neo4j) y archivos de despliegue | Lo usa la interfaz; `python agente.py "pregunta"` |
| HITO 12 | Evaluación con 30 preguntas y 4 métricas | `python evaluar.py`; botón **Métricas** |
| HITO 13 | Dashboard de indicadores | Botón **Dashboard** |
| HITO 14 | Arranque del sistema integrado y propuesta PROCIENCIA | Play a `ejecutar.py`; `generar_propuesta.py` |

## Configuración
Archivo `.env` en la raíz (no se sube a Git): `GROQ_API_KEY`, `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`.
El grafo se carga una vez con `HITO 7/ingesta_Gbd.py`.

## Uso de herramientas de IA
Se usó Claude Code (Anthropic) para programar el agente, la evaluación, el dashboard, la integración y el borrador
de la propuesta. El sistema usa modelos de Groq (gpt-oss) y embeddings BAAI/bge-m3.
