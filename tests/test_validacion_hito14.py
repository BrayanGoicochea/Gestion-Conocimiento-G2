import os
import sys
import unittest
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "HITO 11"))
sys.path.insert(0, os.path.join(ROOT, "HITO 13"))
sys.path.insert(0, os.path.join(ROOT, "HITO 12"))
import seguridad
import agente
import motor_rag
import dashboard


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

    def test_se_oculta_afirmacion_de_eficacia(self):
        resultado = {"respuesta": "Esta planta cura infecciones.", "evidencia": [], "hechos": [],
                     "traza": {}, "herramientas": [], "error": None}
        with patch.object(agente.AGENTE, "invoke", return_value=resultado):
            salida = agente.responder("¿Qué se sabe de esta planta?", "clave")
        self.assertNotIn("cura infecciones", salida["respuesta"])
        self.assertIn("se ocultó", salida["aviso"])

    def test_se_oculta_cita_inventada(self):
        resultado = {"respuesta": "Pertenece a una familia. [Fuente: inventado.pdf, Pág. 1]",
                     "evidencia": [], "hechos": [], "traza": {}, "herramientas": [], "error": None}
        with patch.object(agente.AGENTE, "invoke", return_value=resultado):
            salida = agente.responder("¿Cuál es la familia?", "clave")
        self.assertNotIn("inventado.pdf", salida["respuesta"])

    def test_nombre_incompleto_solo_se_completa_con_evidencia(self):
        planta = {"comun": "Ají de rana", "cientifico": "Abelmoschus esculentus"}
        ev = {"fuente": "documento.pdf", "pagina": 2, "texto": "Abelmoschus esculentus es una planta."}
        with patch.object(motor_rag, "detectar_plantas", return_value=[planta]):
            texto, corregido = agente.completar_nombre_cientifico("nombre científico del ají de rana", "Es Abelmoschus", [ev])
            self.assertTrue(corregido)
            self.assertIn("Abelmoschus esculentus", texto)
            self.assertIn("documento.pdf", texto)
            texto, corregido = agente.completar_nombre_cientifico("nombre científico del ají de rana", "Es Abelmoschus", [])
            self.assertFalse(corregido)
            self.assertIn("No pude confirmar", texto)

    def test_nombres_cientificos_en_conflicto_no_se_sustituyen(self):
        planta = {"comun": "Planta insectívora", "cientifico": "Utricularia foliosa"}
        evidencia = [{"fuente": "Utricularia foliosa.pdf", "pagina": 1, "texto": "Utricularia foliosa"}]
        with patch.object(motor_rag, "detectar_plantas", return_value=[planta]):
            texto, corregido = agente.completar_nombre_cientifico(
                "nombre científico de planta insectívora", "Es Nepenthes sp. [Fuente: Utricularia foliosa.pdf, Pág. 1]", evidencia)
        self.assertFalse(corregido)
        self.assertIn("pueden diferir", texto)

    def test_relacion_con_fuente_inexistente_no_es_admisible(self):
        self.assertFalse(agente.fuente_grafo_disponible({"fuente": "inexistente.pdf"}))
        self.assertFalse(agente.fuente_grafo_disponible({"fuente": "../inexistente.pdf"}))
        self.assertTrue(agente.fuente_grafo_disponible({"fuente": "Achiote_Bixa_orellana_W4252131145.pdf"}))

    def test_nombre_completo_cita_fragmento_en_vez_de_grafo_no_verificado(self):
        planta = {"comun": "Achiote", "cientifico": "Bixa orellana"}
        evidencia = [{"fuente": "documento.pdf", "pagina": 2, "texto": "Bixa orellana"}]
        with patch.object(motor_rag, "detectar_plantas", return_value=[planta]):
            texto, corregido = agente.completar_nombre_cientifico(
                "nombre científico de achiote", "Es Bixa orellana. [Grafo: sin respaldo]", evidencia)
        self.assertTrue(corregido)
        self.assertIn("[Fuente: documento.pdf, Pág. 2]", texto)
        self.assertNotIn("[Grafo:", texto)

    def test_consulta_directa_exige_fragmento_y_senala_conflicto(self):
        planta = {"comun": "Achiote", "cientifico": "Bixa orellana", "archivos": ["a.pdf"]}
        evidencia = [{"fuente": "a.pdf", "pagina": 1, "texto": "Bixa orellana"}]
        with patch.object(motor_rag, "detectar_plantas", return_value=[planta]), \
             patch.object(motor_rag, "recuperar", return_value=(evidencia, {})), \
             patch.object(agente.usos, "hechos_de_planta", return_value=[]):
            r = agente.consulta_cientifica_directa("nombre científico del achiote", 4, [], False)
        self.assertIn("Bixa orellana", r["respuesta"])
        self.assertEqual(r["verificadas"], 1)
        conflicto = [{"relacion": "TIENE_NOMBRE_CIENTIFICO", "objeto": "Otra especie"}]
        with patch.object(motor_rag, "detectar_plantas", return_value=[planta]), \
             patch.object(motor_rag, "recuperar", return_value=(evidencia, {})), \
             patch.object(agente.usos, "hechos_de_planta", return_value=conflicto), \
             patch.object(agente, "referencia_taxonomica", return_value=None):
            r = agente.consulta_cientifica_directa("nombre científico del achiote", 4, [], False)
        self.assertIn("pueden diferir", r["respuesta"])

    def test_consulta_directa_busca_el_nombre_en_las_fichas(self):
        planta = {"comun": "Achiote", "cientifico": "Bixa orellana", "archivos": ["a.pdf"]}
        ev = {"fuente": "a.pdf", "pagina": 2, "texto": "Bixa orellana", "id_chunk": 5}
        traza = {"vector": [1.0], "finales": [], "candidatos_foco": []}
        with patch.object(motor_rag, "detectar_plantas", return_value=[planta]), \
             patch.object(motor_rag, "recuperar", return_value=([], traza)), \
             patch.object(motor_rag, "buscar_nombre_literal", return_value=ev), \
             patch.object(agente.usos, "hechos_de_planta", return_value=[]):
            r = agente.consulta_cientifica_directa("nombre científico del achiote", 4, [], False)
        self.assertEqual(r["evidencia"][0]["id_chunk"], 5)
        self.assertEqual(r["verificadas"], 1)

    def test_busqueda_literal_limita_fuentes_y_elige_similitud(self):
        import numpy as np
        class C:
            vectores = np.array([[0.5, 0.0], [0.9, 0.0], [1.0, 0.0]], dtype=np.float32)
            def get(self, **kwargs):
                return {"metadatas": [{"fuente": "a.pdf", "pagina": 1, "id_chunk": 1},
                                      {"fuente": "a.pdf", "pagina": 2, "id_chunk": 2},
                                      {"fuente": "otro.pdf", "pagina": 1, "id_chunk": 3}],
                        "documents": ["Bixa orellana", "Bixa orellana", "Bixa orellana"]}
        with patch.object(motor_rag, "cargar_recursos", return_value=(C(), None)):
            r = motor_rag.buscar_nombre_literal("Bixa orellana", ["a.pdf"], [1.0, 0.0])
        self.assertEqual(r["id_chunk"], 2)
        self.assertEqual(r["fuente"], "a.pdf")

    def test_familias_contradictorias_generan_abstencion(self):
        planta = {"comun": "Barbasco", "cientifico": "Testus fictivus", "archivos": []}
        hechos = [{"relacion": "PERTENECE_A_FAMILIA", "objeto": "Fabaceae"},
                  {"relacion": "PERTENECE_A_FAMILIA", "objeto": "Phyllanthaceae"}]
        with patch.object(motor_rag, "detectar_plantas", return_value=[planta]), \
             patch.object(motor_rag, "recuperar", return_value=([], {"vector": [1.0], "candidatos_foco": []})), \
             patch.object(agente.usos, "hechos_de_planta", return_value=hechos):
            r = agente.consulta_familia_directa("familia botanica de barbasco", 4, [], False)
        self.assertIn("registros del grafo difieren", r["respuesta"])
        self.assertEqual(r["total_citas"], 0)

    def test_fuente_externa_no_confirma_identidad_local(self):
        planta = {"comun": "Achiote", "cientifico": "Bixa orellana", "archivos": []}
        hechos = [{"relacion": "PERTENECE_A_FAMILIA", "objeto": "Bixaceae"},
                  {"relacion": "PERTENECE_A_FAMILIA", "objeto": "Buaceae"}]
        with patch.object(motor_rag, "detectar_plantas", return_value=[planta]), \
             patch.object(motor_rag, "recuperar", return_value=([], {"vector": [1.0], "candidatos_foco": []})), \
             patch.object(agente.usos, "hechos_de_planta", return_value=hechos):
            r = agente.consulta_familia_directa("familia de achiote", 4, [], False)
        self.assertIn("Bixaceae", r["respuesta"])
        self.assertIn("powo.science.kew.org", r["respuesta"])
        self.assertIn("no confirma por sí sola", r["aviso"])

    def test_reescritura_desactivada_no_llama_al_modelo(self):
        with patch.object(agente, "cliente_groq", side_effect=AssertionError("llamada inesperada")):
            resultado = agente.decidir({"pregunta": "albahaca", "api_key": "x", "reescribir": False})
            self.assertEqual(resultado["consulta"], "albahaca")

    def test_limite_de_servicio_no_expone_detalles(self):
        class ErrorLimite(Exception):
            status_code = 429
        class Completions:
            def create(self, **kwargs):
                raise ErrorLimite("información interna privada")
        class Chat:
            completions = Completions()
        class Cliente:
            chat = Chat()
        with patch.object(agente, "cliente_groq", return_value=Cliente()):
            r = agente.redactar({"pregunta": "prueba", "consulta": "prueba", "evidencia": [], "api_key": "x"})
        self.assertEqual(r["error"], "limite")
        self.assertNotIn("privada", str(r))

    def test_agregado_persistente_no_incluye_preguntas(self):
        llamadas = []
        class Resultado:
            def consume(self):
                return None
        class Sesion:
            def __enter__(self): return self
            def __exit__(self, *_): return False
            def run(self, sentencia, **parametros):
                llamadas.append((sentencia, parametros))
                return Resultado()
        class Driver:
            def session(self): return Sesion()
        with patch.object(agente, "grafo_conectado", return_value=(Driver(), [])):
            self.assertTrue(dashboard.registrar_agregado(1.5, ["consultar_grafo"], 2, 1, [{}], ""))
        self.assertEqual(llamadas[0][1]["citas"], 2)
        self.assertNotIn("pregunta", llamadas[0][1])
        self.assertNotIn("usuario", llamadas[0][1])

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
