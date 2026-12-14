# Interfaz · Saberes Tsáchila

La aplicación utiliza por defecto el índice compacto de `HITO 11/vectores_f16.npz`, los fragmentos de `HITO 9/chunks_tsachila.jsonl` y el modelo ONNX de `Xenova/bge-m3`, tanto localmente como en la nube. La primera carga necesita descargar el modelo. Si se establece explícitamente `MODO_CHROMA=1`, se usa la base Chroma local: debe reconstruirse y comprobarse cuando cambien los fragmentos.

## Ejecución local

Desde la raíz del repositorio:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run INTERFAZ/app.py
```

La app abre en `http://localhost:8501`. Para respuestas generadas configura `GROQ_API_KEY` en el `.env` local ignorado por Git o en los secretos privados de Streamlit. Para el grafo configura también `NEO4J_URI`, `NEO4J_USERNAME` y `NEO4J_PASSWORD`. Nunca imprimas ni compartas sus valores, ni incluyas credenciales en Git.

## Lectura de resultados

- El catálogo muestra todas sus plantas y la cantidad de fichas presentes en el índice. Una ficha indexada no demuestra que sea pertinente o suficiente.
- Las citas que coinciden con el contexto indican que el identificador de fuente y página o el hecho del grafo estuvieron disponibles; no verifican que el contenido respalde la afirmación ni su eficacia clínica. Los hechos del grafo no siempre tienen página.
- Las respuestas de salud se tratan con reglas preventivas y los usos tradicionales son información documental, no una indicación médica. Los filtros automáticos no sustituyen revisión profesional.
- El dashboard separa estado técnico, calidad histórica y experiencia. Su registro local es temporal y no guarda las preguntas.
