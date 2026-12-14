"""HITO 14 - Sistema integrado (agente + grafo + métricas + dashboard).

Dale PLAY a este archivo: se abre en http://localhost:8501
"""
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    subprocess.run([sys.executable, "-m", "streamlit", "run", os.path.join(RAIZ, "INTERFAZ", "app.py")])
