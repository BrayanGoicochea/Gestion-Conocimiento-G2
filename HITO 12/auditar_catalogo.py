"""Auditoría reproducible del catálogo por recuperación literal; requiere sentence-transformers."""
import json,sys,os,unicodedata,re
from pathlib import Path
import numpy as np
from sentence_transformers import SentenceTransformer
os.chdir(Path(__file__).resolve().parent.parent)
sys.path.insert(0, 'HITO 11')
import nube
cat=json.loads(Path('INTERFAZ/catalogo_plantas.json').read_text(encoding='utf8'))
model=SentenceTransformer('BAAI/bge-m3',device='cpu',local_files_only=True)
queries=[f'¿Qué información documental existe sobre {p["comun"]} ({p["cientifico"]})?' for p in cat]
print('Vectorizando',len(queries),'consultas',flush=True)
emb=model.encode(queries,batch_size=8,normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=True)
c=nube.Coleccion()
def norm(s):return ' '.join(''.join(x for x in unicodedata.normalize('NFD',s.casefold()) if unicodedata.category(x)!='Mn').split())
results=[]
for p,v in zip(cat,emb):
 res=c.query([v],n_results=4,where={'fuente':{'$in':p['archivos']}})
 docs=res['documents'][0];metas=res['metadatas'][0]
 sci=re.sub(r'\s*\([^)]*\)','',p['cientifico']).replace('…','').strip()
 common=norm(p['comun']);sci=norm(sci)
 relevant=[(m['fuente'],m['pagina']) for t,m in zip(docs,metas) if (len(common)>3 and common in norm(t)) or (len(sci)>3 and sci in norm(t))]
 results.append({'planta':p['comun'],'consulta':queries[len(results)],'documentos_recuperados':len(docs),'nombre_en_fragmento':bool(relevant),'referencias': [{'fuente':m['fuente'],'pagina':m['pagina']} for m in metas]})
path=Path('VALIDACION_RECUPERACION_42.json');path.write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('recuperan documentos',sum(r['documentos_recuperados']>0 for r in results),'nombre literal',sum(r['nombre_en_fragmento'] for r in results),flush=True)
for r in results:
 if not r['nombre_en_fragmento']: print('REVISAR',r['planta'],flush=True)
