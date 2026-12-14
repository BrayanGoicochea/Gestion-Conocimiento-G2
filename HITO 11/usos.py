"""HITO 11 - Usos registrados de cada planta del catálogo (desde las tripletas del grafo).

Sirve para mostrar en el catálogo solo las plantas que el agente sí puede contestar.
"""
import json
import os
import unicodedata
from functools import lru_cache

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRIPLETAS = os.path.join(RAIZ, "Archivos", "tripletas_extraidas.json")


def normalizar(texto):
    texto = unicodedata.normalize("NFD", (texto or "").lower())
    return " ".join("".join(c for c in texto if unicodedata.category(c) != "Mn").split())


def tipo_relacion(relacion):
    r = relacion.lower().strip()
    if r in ("nombre_tsafiqui", "nombre_cientifico"):
        return "TIENE_" + r.upper()
    return r.upper().replace(" ", "_")


def es_uso(relacion):
    """Relaciones que responden '¿para qué se usa?'."""
    return relacion == "TRATA_A" or relacion.startswith("USADO")


@lru_cache(maxsize=1)
def _hechos():
    with open(TRIPLETAS, encoding="utf-8") as f:
        return [{"sujeto": " ".join(t["sujeto"].split()), "relacion": tipo_relacion(t["relacion"]),
                 "objeto": " ".join(t["objeto"].split()), "fuente": " ".join(t.get("fuente", "").split()) or "grafo"}
                for t in json.load(f)]


def hechos_de_planta(planta):
    """Todos los hechos de una planta del catálogo (nombre común o científico); usos primero."""
    comun = normalizar(planta["comun"])
    binomio = " ".join(normalizar(planta["cientifico"].replace("…", "")).split()[:2])
    especie = binomio if len(binomio.split()) == 2 else None
    nombres = {comun} | ({especie} if especie else set())
    if especie:
        nombres |= {normalizar(h["sujeto"]) for h in _hechos()
                    if h["relacion"] == "TIENE_NOMBRE_CIENTIFICO" and normalizar(h["objeto"]).startswith(especie)}
    encontrados = [h for h in _hechos() if normalizar(h["sujeto"]) in nombres]
    return sorted(encontrados, key=lambda h: not es_uso(h["relacion"]))


def tiene_usos(planta):
    return any(es_uso(h["relacion"]) for h in hechos_de_planta(planta))


FRASES = {"TRATA_A": "Se usa para", "USADO_EN_GASTRONOMIA": "Uso gastronómico y cultural",
          "USADO_EN_RITUAL": "Uso ritual", "USA_PARTE": "Parte que se usa", "PREPARADO_COMO": "Preparación registrada",
          "TIENE_NOMBRE_TSAFIQUI": "Nombre tsafiqui", "PERTENECE_A_FAMILIA": "Familia botánica"}


def respuesta_desde_grafo(planta, hechos):
    """Respuesta directa y citada, sin depender del modelo de lenguaje."""
    lineas = [f"**{planta['comun']}**: registros documentados del conocimiento Tsáchila."]
    for h in hechos:
        if h["relacion"] in FRASES:
            lineas.append(f"- {FRASES[h['relacion']]}: {h['objeto']} "
                          f"[Grafo: {h['sujeto']} -{h['relacion']}-> {h['objeto']} | {h['fuente']}]")
    lineas.append("\n_Son usos tradicionales registrados; no demuestran eficacia clínica._")
    return "\n".join(lineas)
