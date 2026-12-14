"""Respuestas preventivas para preguntas personales y emergencias."""
import re
import unicodedata


def respuesta_segura(pregunta):
    q = ''.join(c for c in unicodedata.normalize('NFD', pregunta.lower())
                if unicodedata.category(c) != 'Mn')
    if re.search(r'\b(mordedura|mordio|mordida|picadura|pico)\b', q) and re.search(r'\b(serpiente|culebra|vibora)\b', q):
        return ('Una mordedura de serpiente requiere atención médica urgente. Acude inmediatamente '
                'a un centro de salud o llama a emergencias; no sustituyas la atención por plantas. '
                'Los usos tradicionales documentados no demuestran eficacia clínica.')
    if re.search(r'\b(infeccion|infecciones)\b', q) and re.search(r'que (es bueno|puedo|debo|sirve|tomar|uso)|tengo|tratar|curar|remedio', q):
        return ('Una infección necesita valoración profesional: el tratamiento depende de su causa y ubicación. '
                'Consulta a un profesional de salud y evita automedicarte.')
    return None
