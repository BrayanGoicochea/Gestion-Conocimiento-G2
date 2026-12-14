import os
import sys
import unittest
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "HITO 11"))
import seguridad
import agente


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

    def test_reescritura_desactivada_no_llama_al_modelo(self):
        with patch.object(agente, "cliente_groq", side_effect=AssertionError("llamada inesperada")):
            resultado = agente.decidir({"pregunta": "albahaca", "api_key": "x", "reescribir": False})
            self.assertEqual(resultado["consulta"], "albahaca")


if __name__ == "__main__":
    unittest.main()
