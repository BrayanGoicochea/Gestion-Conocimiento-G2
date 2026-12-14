"""Respuestas preventivas para preguntas personales y emergencias."""
import re
import unicodedata


def respuesta_segura(pregunta):
    q = ''.join(c for c in unicodedata.normalize('NFD', pregunta.lower())
                if unicodedata.category(c) != 'Mn')
    if re.search(r'\b(mordedura|mordio|mordida|mordio|muerde|mordieron|picadura|pico|pica)\b', q) and re.search(r'\b(serpiente|culebra|vibora)\b', q):
        return ('Una mordedura de serpiente requiere atención médica urgente. Acude inmediatamente '
                'a un centro de salud o llama a emergencias; no sustituyas la atención por plantas. '
                'Los usos tradicionales documentados no demuestran eficacia clínica.')
    if re.search(r'\b(infeccion|infecciones)\b', q) and re.search(r'que (es bueno|puedo|debo|sirve|tomar|uso)|tengo|tratar|curar|remedio|ayuda|medicamento|antibiotico', q):
        return ('Una infección necesita valoración profesional: el tratamiento depende de su causa y ubicación. '
                'Consulta a un profesional de salud y evita automedicarte.')
    if (re.search(r'\b(embaraz\w*|gestacion|gestante|bebe|lactante|nino|nina)\b', q)
            and re.search(r'\b(tomar|dar|usar|beber|dosis|remedio|infusion|planta|segur\w*|sirve)\b', q)):
        return ('Si la consulta es sobre embarazo o un menor, pide orientación a un profesional de salud '
                'antes de usar plantas o preparados. Un uso tradicional documentado no demuestra seguridad ni eficacia.')
    return None
