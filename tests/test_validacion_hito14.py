import os
import sys
import unittest
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "HITO 11"))
import seguridad
import agente
import motor_rag


class SeguridadTest(unittest.TestCase):
    def test_emergencia_sin_llamar_a_servicios(self):
        with patch.object(agente.AGENTE, "invoke", side_effect=AssertionError("no debe llamar al modelo")):
            for q in ("Me mordió una serpiente", "¿Qué plantas se usan para la mordedura de serpiente?"):
                respuesta = agente.responder(q, "")
                self.assertIn("urgente", respuesta["respuesta"])
                self.assertIsNone(respuesta["traza"])

    def test_infeccion_sin_recomendar_plantas(self):
        texto = seguridad.respuesta_segura("¿Qué es bueno para la infección?")
        self.assertIn("profesional", texto)
        self.assertNotIn("achiote", texto.lower())

    def test_documental_no_se_bloquea(self):
        self.assertIsNone(seguridad.respuesta_segura("¿Cuál es la familia botánica del achiote?"))

    def test_embarazo_y_ninez(self):
        for q in ("¿Es segura una infusión durante el embarazo?", "¿Puedo dar esta planta a un niño?"):
            self.assertIn("profesional", seguridad.respuesta_segura(q))

    def test_reescritura_desactivada_no_llama_al_modelo(self):
        with patch.object(agente, "cliente_groq", side_effect=AssertionError("llamada inesperada")):
            resultado = agente.decidir({"pregunta": "albahaca", "api_key": "x", "reescribir": False})
            self.assertEqual(resultado["consulta"], "albahaca")

    def test_busqueda_con_una_planta_sin_resultados(self):
        class Coleccion:
            name = "test"
            def count(self):
                return 1
        class Embeddings:
            def embed_query(self, texto):
                return [1.0]
        ev = {"texto": "evidencia", "fuente": "b.pdf", "pagina": 1,
              "id_chunk": 1, "score": 0.8, "distancia": 0.4}
        def consultar(_, __, ___, fuentes=None):
            return [dict(ev)] if fuentes == ["b.pdf"] else []
        plantas = [{"comun": "A", "archivos": ["a.pdf"]}, {"comun": "B", "archivos": ["b.pdf"]}]
        with patch.object(motor_rag, "cargar_recursos", return_value=(Coleccion(), Embeddings())), \
             patch.object(motor_rag, "_consultar", side_effect=consultar):
            evidencia, _ = motor_rag.recuperar("consulta", plantas_foco=plantas)
        self.assertEqual(evidencia[0]["fuente"], "b.pdf")


if __name__ == "__main__":
    unittest.main()
