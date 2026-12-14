"""HITO 11 - Versión ligera para la nube (sin torch ni ChromaDB).

- Vectoriza la pregunta con bge-m3 comprimido (ONNX int8), unas 4 veces más pequeño.
- Busca en un índice compacto (vectores float16 + chunks del HITO 9) con numpy.
`python nube.py` genera el índice compacto a partir de la base vectorial local.
"""
import json
import os

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
CHUNKS = os.path.join(RAIZ, "HITO 9", "chunks_tsachila.jsonl")
VECTORES = os.path.join(AQUI, "vectores_f16.npz")
MODELO = "Xenova/bge-m3"
ARCHIVOS_MODELO = ("onnx/model_int8.onnx", "tokenizer.json")


class EmbeddingsONNX:
    def __init__(self, carpeta=None):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        if carpeta:
            rutas = [os.path.join(carpeta, a) for a in ARCHIVOS_MODELO]
        else:
            from huggingface_hub import hf_hub_download
            rutas = [hf_hub_download(MODELO, a) for a in ARCHIVOS_MODELO]
        opciones = ort.SessionOptions()
        opciones.enable_cpu_mem_arena = False  # menos memoria en servidores pequeños
        self.sesion = ort.InferenceSession(rutas[0], opciones, providers=["CPUExecutionProvider"])
        self.tokenizador = Tokenizer.from_file(rutas[1])
        self.tokenizador.enable_truncation(512)

    def embed_query(self, texto):
        codigo = self.tokenizador.encode(texto)
        datos = {"input_ids": np.array([codigo.ids], dtype=np.int64),
                 "attention_mask": np.array([codigo.attention_mask], dtype=np.int64)}
        entradas = {e.name: datos[e.name] for e in self.sesion.get_inputs()}
        vector = self.sesion.run(None, entradas)[0][0, 0]  # token [CLS]
        return (vector / np.linalg.norm(vector)).tolist()


class Coleccion:
    """Imita lo que motor_rag usa de una colección de ChromaDB."""
    name = "indice_compacto"

    def __init__(self):
        with open(CHUNKS, encoding="utf-8") as f:
            chunks = {c["id_chunk"]: c for c in map(json.loads, filter(str.strip, f))}
        datos = np.load(VECTORES)
        self.ids = datos["ids"]
        self.vectores = datos["vectores"].astype(np.float32)
        self.documentos = [chunks[int(i)]["texto"] for i in self.ids]
        self.metadatos = [{k: chunks[int(i)][k] for k in ("fuente", "pagina", "id_chunk")} for i in self.ids]

    def count(self):
        return len(self.ids)

    def get(self, include=None, **_):
        return {"metadatas": self.metadatos, "documents": self.documentos}

    def query(self, query_embeddings, n_results=10, where=None, include=None):
        similitud = self.vectores @ np.asarray(query_embeddings[0], dtype=np.float32)
        if where:
            permitidas = where["fuente"]
            permitidas = set(permitidas["$in"]) if isinstance(permitidas, dict) else {permitidas}
            similitud = np.where([m["fuente"] in permitidas for m in self.metadatos], similitud, -np.inf)
        orden = np.argsort(-similitud)[:n_results]
        orden = [i for i in orden if np.isfinite(similitud[i])]
        return {"ids": [[str(self.ids[i]) for i in orden]],
                "documents": [[self.documentos[i] for i in orden]],
                "metadatas": [[self.metadatos[i] for i in orden]],
                # distancia L2 al cuadrado, como ChromaDB, para vectores normalizados
                "distances": [[float(max(0.0, 2 - 2 * similitud[i])) for i in orden]]}


def cargar_recursos():
    return Coleccion(), EmbeddingsONNX(os.environ.get("MODELO_ONNX_DIR"))


def exportar():
    """Copia los vectores de la base local a un archivo pequeño que sí entra en GitHub."""
    import chromadb
    cliente = chromadb.PersistentClient(path=os.path.join(RAIZ, "HITO 9", "chroma_db_tsachila"))
    coleccion = max(cliente.list_collections(), key=lambda c: c.count())
    ids, vectores, total = [], [], coleccion.count()
    for inicio in range(0, total, 5000):
        parte = coleccion.get(include=["embeddings", "metadatas"], limit=5000, offset=inicio)
        ids += [m["id_chunk"] for m in parte["metadatas"]]
        vectores.append(np.asarray(parte["embeddings"], dtype=np.float16))
    np.savez_compressed(VECTORES, ids=np.array(ids, dtype=np.int32), vectores=np.concatenate(vectores))
    print(f"{len(ids)} vectores -> {VECTORES} ({os.path.getsize(VECTORES) / 1e6:.1f} MB)")


if __name__ == "__main__":
    exportar()
