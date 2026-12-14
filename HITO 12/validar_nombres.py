"""Ejecuta 42 consultas de nombre científico sin Groq y conserva el resultado local."""
import os,sys,json
from pathlib import Path
os.chdir(Path(__file__).resolve().parent.parent)
os.environ['MODO_NUBE']='1'
sys.path.insert(0,'HITO 11')
import agente
cat=json.loads(Path('INTERFAZ/catalogo_plantas.json').read_text(encoding='utf8'));out=[]
for i,p in enumerate(cat,1):
 q=f"¿Cuál es el nombre científico de {p['comun']}?"
 try:
  r=agente.responder(q,'',plantas=[p],reescribir=False)
  item={'planta':p['comun'],'respuesta':r.get('respuesta',''),'citas':r.get('total_citas',0),'coincidentes':r.get('verificadas',0),'aviso':r.get('aviso',''),'error':r.get('error'),'modo':r.get('modo')}
 except Exception as e:item={'planta':p['comun'],'error':type(e).__name__}
 out.append(item)
 print(f"{i:02d}/42 {p['comun']}: modo={item.get('modo')} error={item.get('error')} citas={item.get('coincidentes',0)}/{item.get('citas',0)}",flush=True)
Path('VALIDACION_DIRECTA_42.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
