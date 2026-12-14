# Despliegue en Hugging Face Spaces (SDK Docker). Se copia a la raíz del Space junto con
# INTERFAZ/, "HITO 9/" (con chroma_db_tsachila), "HITO 10/" a "HITO 14/" y Archivos/tripletas_extraidas.json.
# Las claves (GROQ_API_KEY, NEO4J_*) van en Settings > Secrets, nunca en el repositorio.
FROM python:3.12-slim
WORKDIR /app
COPY ["HITO 11/requirements.txt", "requirements.txt"]
RUN pip install --no-cache-dir -r requirements.txt
RUN python -c "from huggingface_hub import snapshot_download as d; d('BAAI/bge-m3', ignore_patterns=['onnx/*','*.safetensors'])"
COPY . .
EXPOSE 7860
CMD ["streamlit", "run", "INTERFAZ/app.py", "--server.address", "0.0.0.0", "--server.port", "7860"]
