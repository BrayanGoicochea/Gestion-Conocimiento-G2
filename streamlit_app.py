"""Entrada para Streamlit Community Cloud (HITO 11). En tu PC usa HITO 14/ejecutar.py."""
import os
import runpy
import sys

import streamlit as st

RAIZ = os.path.dirname(os.path.abspath(__file__))
os.environ["MODO_NUBE"] = "1"
sys.path.insert(0, os.path.join(RAIZ, "HITO 11"))
try:  # las claves de Settings > Secrets pasan a variables de entorno
    for clave, valor in st.secrets.items():
        os.environ.setdefault(clave, str(valor))
except FileNotFoundError:
    pass
runpy.run_path(os.path.join(RAIZ, "INTERFAZ", "app.py"), run_name="__main__")
