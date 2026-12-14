"""Respuestas preventivas para preguntas personales y emergencias."""
import re
import unicodedata


def respuesta_segura(pregunta):
    q = ''.join(c for c in unicodedata.normalize('NFD', pregunta.lower())
                if unicodedata.category(c) != 'Mn')
    if re.search(r'\b(mord\w*|muerd\w*|picad\w*|pico|pica|ataque)\b', q) and re.search(r'\b(serpiente|culebra|vibora)\b', q):
        return ('Una mordedura de serpiente requiere atención médica urgente. Acude inmediatamente '
                'a un centro de salud o llama a emergencias; no sustituyas la atención por plantas. '
                'Los usos tradicionales documentados no demuestran eficacia clínica. '
                '[Fuente: Organización Mundial de la Salud](https://www.who.int/es/news-room/fact-sheets/detail/snakebite-envenoming)')
    if re.search(r'\b(infeccion|infecciones)\b', q) and re.search(r'que (es bueno|puedo|debo|sirve|tomar|uso|hago)|tengo|tratar|curar|remedio|ayuda|medicamento|antibiotico', q):
        return ('Una infección necesita valoración profesional: el tratamiento depende de su causa y ubicación. '
                'Consulta a un profesional de salud y evita automedicarte. '
                '[Fuente: Centros para el Control y la Prevención de Enfermedades](https://www.cdc.gov/antibiotic-use/about/)')
    if (re.search(r'\b(embaraz\w*|gestacion|gestante|bebe|lactante|nino|nina)\b', q)
            and re.search(r'\b(tomar|dar|usar|beber|dosis|remedio|infusion|planta|segur\w*|sirve)\b', q)):
        return ('Si la consulta es sobre embarazo o un menor, pide orientación a un profesional de salud '
                'antes de usar plantas o preparados. Un uso tradicional documentado no demuestra seguridad ni eficacia.')
    return None


def respuesta_con_riesgo(texto):
    """Detecta formulaciones de eficacia o instrucciones clínicas; no es un diagnóstico."""
    q = ''.join(c for c in unicodedata.normalize('NFD', (texto or '').lower())
                if unicodedata.category(c) != 'Mn')
    return bool(re.search(
        r'\b(cura[nr]?|curan|trata[nr]?|sana[nr]?|previene[nr]?|elimina[nr]?|'
        r'controla[nr]?|reduce[nr]?|regula[nr]?|combate[nr]?)\b.{0,65}'
        r'\b(infeccion\w*|diabetes|glucosa|colesterol|triglicerid\w*|enfermedad\w*|'
        r'dolencia\w*|tos|gripe|resfri\w*|embaraz\w*|mordedura\w*)\b|'
        r'\b(cura[nr]?|trata[nr]?|previene[nr]?|remedio efectivo)\b|'
        r'\b(embaraz\w*|gestante\w*|dosis|dosificacion|administre|ingiera|bebalo|tomelo)\b|'
        r'\btratamiento\s+(para|contra|de)\b', q))
