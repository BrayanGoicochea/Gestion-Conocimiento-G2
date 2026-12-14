"""Diseño de la interfaz: fondo, menú lateral y portada animada con foto."""
import base64
import os
from functools import lru_cache
from urllib.parse import quote

import streamlit as st

FOTO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tsachilas.jpg")


@lru_cache(maxsize=1)
def _foto():
    with open(FOTO, "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()


# Patrón de hojas y franjas (inspirado en las pinturas corporales) para el fondo
PATRON = "data:image/svg+xml," + quote(
    "<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160' fill='none' stroke='#047857' "
    "stroke-opacity='.09' stroke-width='1.6'><path d='M30 62C30 40 46 28 68 28c0 22-16 34-38 34Zm0 0 24-22'/>"
    "<path d='M112 96c18 0 28 12 28 32-18 0-28-12-28-32Zm0 0 17 20'/>"
    "<path d='M96 26h40M96 35h40M20 120h38M20 129h38'/><circle cx='80' cy='92' r='3'/></svg>")

TEMA = """<style>
.stApp{background:url("__PATRON__"),
 radial-gradient(900px 500px at 100% 0%,rgba(252,211,77,.22),transparent 65%),
 radial-gradient(900px 600px at 0% 100%,rgba(16,185,129,.18),transparent 65%),#f7faf5;
 background-attachment:fixed}
header[data-testid="stHeader"]{background:transparent}
[data-testid="stBottom"],[data-testid="stBottom"]>div,[data-testid="stBottomBlockContainer"]{background:transparent!important}
[data-testid="stChatInput"]{background:#fff;border-radius:20px;box-shadow:0 8px 26px rgba(6,78,59,.14)}
.block-container{padding-top:2.2rem}

/* ---------- Menú lateral ---------- */
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#042f24 0%,#065f46 70%,#047857 100%)!important;
 border-right:0!important;box-shadow:6px 0 24px rgba(6,47,36,.18)}
section[data-testid="stSidebar"] button[kind="headerNoPadding"],
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] span{color:#d1fae5!important}
.marca{display:flex;align-items:center;gap:.7rem;padding:.2rem 0 1rem;margin-bottom:.4rem;
 border-bottom:1px solid rgba(255,255,255,.15)}
.marca i{display:flex;align-items:center;justify-content:center;width:46px;height:46px;border-radius:14px;font-style:normal;
 font-size:1.5rem;background:linear-gradient(135deg,#fde68a,#f59e0b);box-shadow:0 6px 16px rgba(245,158,11,.35)}
.marca b{display:block;color:#fff;font-size:1.08rem;line-height:1.2}
.marca span{color:#a7f3d0;font-size:.74rem;letter-spacing:.04em}
.franjas{height:6px;border-radius:6px;margin:.3rem 0 .8rem;
 background:repeating-linear-gradient(90deg,#ef4444 0 14px,#f59e0b 14px 28px,#10b981 28px 42px,#38bdf8 42px 56px,#ec4899 56px 70px)}
section[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([role="radiogroup"]),
section[data-testid="stSidebar"] .stRadio,section[data-testid="stSidebar"] .stRadio>div{width:100%!important}
section[data-testid="stSidebar"] [role="radiogroup"]{gap:.45rem;width:100%}
section[data-testid="stSidebar"] [role="radiogroup"] label{width:100%;margin:0;padding:.7rem .9rem;border-radius:14px;
 background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);transition:all .2s ease;cursor:pointer}
section[data-testid="stSidebar"] [role="radiogroup"] label:hover{background:rgba(255,255,255,.16);transform:translateX(4px)}
section[data-testid="stSidebar"] [role="radiogroup"] label>div:first-child{display:none}
section[data-testid="stSidebar"] [role="radiogroup"] label p{color:#ecfdf5;font-weight:600}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){
 background:linear-gradient(135deg,#fde68a,#fbbf24);border-color:#fde68a;box-shadow:0 8px 18px rgba(245,158,11,.32)}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p{color:#422006}
section[data-testid="stSidebar"] div.stButton>button{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.2);
 color:#ecfdf5;box-shadow:none}
section[data-testid="stSidebar"] div.stButton>button:hover{background:#fff;color:#065f46;border-color:#fff}
section[data-testid="stSidebar"] [data-testid="stExpander"] details{background:#f8fffb;border-radius:14px;border:0}
section[data-testid="stSidebar"] hr{border-color:rgba(255,255,255,.15)}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:#a7f3d0}

/* ---------- Sugerencias ---------- */
[data-testid="stMain"] div.stButton>button{background:rgba(255,255,255,.9);border-bottom:3px solid #fbbf24}
[data-testid="stMain"] div.stButton>button:hover{background:#047857;color:#fff}

/* ---------- Tarjetas del catálogo ---------- */
[data-testid="stColumn"] [data-testid="stVerticalBlock"]:has(>[data-testid="stElementContainer"] .planta-sci){
 background:#fff;border-radius:18px;border-color:#d1fae5;box-shadow:0 8px 20px rgba(6,78,59,.08)}

/* ---------- Cabecera compacta con la foto ---------- */
.hero.compact{background:linear-gradient(90deg,rgba(4,47,36,.97) 25%,rgba(6,95,70,.55)),url("__FOTO__") center 38%/cover}
</style>"""

CSS = """<style>
.portada{position:relative;overflow:hidden;border-radius:28px;background:#043b2d;color:#fff;margin-bottom:1rem;
 box-shadow:0 22px 48px rgba(6,47,36,.3);animation:subir .7s ease both}
.foto{position:relative;overflow:hidden;aspect-ratio:16/6}
.foto img{width:100%;height:100%;object-fit:cover;object-position:50% 30%;animation:acercar 18s ease-in-out infinite alternate}
.foto::after{content:"";position:absolute;inset:0;
 background:linear-gradient(180deg,rgba(4,59,45,0) 45%,rgba(4,59,45,.65) 75%,#043b2d 100%)}
.hoja{position:absolute;top:-30px;z-index:1;opacity:0;animation:caer linear infinite}
.portada-texto{position:relative;z-index:2;margin-top:-4.6rem;padding:0 2rem 1.6rem}
.portada-etiqueta{display:inline-block;font-size:.7rem;letter-spacing:.16em;font-weight:700;padding:.3rem .8rem;
 border-radius:99px;background:#fbbf24;color:#422006}
.portada h1{color:#fff!important;font-size:2.8rem;font-weight:800;line-height:1.05;margin:.6rem 0 .4rem;padding:0;
 text-shadow:0 3px 14px rgba(0,0,0,.55)}
.portada h1 em{font-style:normal;color:#fcd34d}
.portada p{color:#d1fae5;font-size:1rem;margin:0}
.cifras{display:flex;flex-wrap:wrap;gap:.6rem;margin-top:1rem}
.cifra{display:flex;align-items:baseline;gap:.45rem;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.2);
 border-radius:99px;padding:.4rem 1rem}
.cifra b{font-size:1.1rem;font-weight:800;color:#fde68a}.cifra span{font-size:.76rem;color:#d1fae5}
.ribete{height:7px;background:repeating-linear-gradient(90deg,#ef4444 0 22px,#f59e0b 22px 44px,#10b981 44px 66px,#38bdf8 66px 88px,#ec4899 88px 110px)}
.ruta{position:relative;display:grid;grid-template-columns:repeat(4,1fr);gap:.8rem;margin:1.2rem 0 .4rem}
.ruta::before{content:"";position:absolute;left:8%;right:8%;top:38px;height:2px;
 background:linear-gradient(90deg,transparent,#10b981,#fbbf24,#10b981,transparent);background-size:200% 100%;animation:fluir 4s linear infinite}
.paso-ruta{position:relative;text-align:center;background:rgba(255,255,255,.88);border:1px solid #d1fae5;border-radius:18px;
 padding:.8rem .5rem;box-shadow:0 8px 20px rgba(6,78,59,.08);animation:subir .7s ease both;transition:transform .2s}
.paso-ruta:hover{transform:translateY(-5px)}
.paso-ruta i{position:relative;display:flex;align-items:center;justify-content:center;width:52px;height:52px;margin:0 auto .4rem;
 border-radius:50%;font-style:normal;font-size:1.5rem;background:#ecfdf5;border:2px solid #a7f3d0;animation:flotar 4s ease-in-out infinite}
.paso-ruta b{display:block;color:#064e3b;font-size:.9rem}.paso-ruta span{color:#6b7280;font-size:.72rem}
@keyframes subir{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes acercar{from{transform:scale(1)}to{transform:scale(1.06)}}
@keyframes flotar{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
@keyframes fluir{from{background-position:200% 0}to{background-position:0 0}}
@keyframes caer{0%{transform:translate(0,0) rotate(0);opacity:0}12%{opacity:.7}
 100%{transform:translate(60px,420px) rotate(340deg);opacity:0}}
@media (min-width:761px) and (max-height:820px){
 .foto{max-height:33vh}.foto img{object-position:50% 24%}
 .portada h1{font-size:2.2rem;margin:.4rem 0 .25rem}.cifras{margin-top:.55rem}.cifra{padding:.25rem .9rem}
 .portada-texto{padding-bottom:.9rem}}
@media (max-width:760px){
 .portada{border-radius:20px}.foto{aspect-ratio:16/10}
 .portada-texto{margin-top:-3.4rem;padding:0 1rem 1.1rem}
 .portada h1{font-size:2rem}.portada p{font-size:.88rem}
 .ruta{grid-template-columns:repeat(2,1fr)}.ruta::before{display:none}}
@media (prefers-reduced-motion:reduce){.portada,.portada *,.ruta::before,.paso-ruta,.paso-ruta i{animation:none!important}.hoja{display:none}}
</style>"""

ARRIBA = """<script>
(() => {
  let tocado = false;
  ["wheel", "touchstart", "pointerdown", "keydown"].forEach(
    e => window.addEventListener(e, ev => { if (ev.isTrusted) tocado = true; }, {capture: true}));
  [0, 150, 400, 900, 1600, 2500, 3500].forEach(ms => setTimeout(() => {
    const c = document.querySelector('[data-testid="stAppScrollToBottomContainer"]');
    if (tocado || !c || !document.querySelector(".portada")) return;
    c.dispatchEvent(new WheelEvent("wheel", {deltaY: -1, bubbles: true}));  // suelta el anclaje al final
    c.scrollTop = 0;
  }, ms));
})();
</script>"""

# (icono, título, detalle)
RUTA = [("🌱", "Planta", "nombre y familia"), ("🩺", "Dolencia", "para qué se usa"),
        ("🧪", "Preparación", "parte y modo"), ("🗣️", "Tsafiqui", "la lengua propia")]
# (icono, posición %, duración s, retraso s, tamaño rem)
HOJAS = [("🍃", 5, 11, 0, 1.3), ("🌿", 21, 14, 3, 1.1), ("🍃", 46, 15, 1, 1.0),
         ("🌿", 67, 10, 5, 1.3), ("🍃", 90, 12, 7, 1.2)]


def aplicar_estilo():
    """Fondo, menú lateral y detalles generales; se llama en todas las vistas."""
    st.markdown(TEMA.replace("__PATRON__", PATRON).replace("__FOTO__", _foto()), unsafe_allow_html=True)


def marca_lateral():
    st.markdown('<div class="marca"><i>🌿</i><div><b>Saberes Tsáchila</b><span>Medicina ancestral</span></div></div>'
                '<div class="franjas"></div>', unsafe_allow_html=True)


def mostrar_portada(cifras):
    """cifras: lista de (valor, etiqueta)."""
    hojas = "".join(f'<span class="hoja" style="left:{x}%;animation-duration:{d}s;animation-delay:{r}s;'
                    f'font-size:{t}rem">{i}</span>' for i, x, d, r, t in HOJAS)
    datos = "".join(f'<div class="cifra"><b>{v}</b><span>{e}</span></div>' for v, e in cifras)
    st.markdown(CSS + f'<div class="portada">{hojas}'
                f'<div class="foto"><img src="{_foto()}" alt="Integrantes del pueblo Tsáchila con su vestimenta tradicional"></div>'
                '<div class="portada-texto"><span class="portada-etiqueta">CONOCIMIENTO ANCESTRAL</span>'
                '<h1>Saberes <em>Tsáchila</em></h1>'
                '<p>Plantas, usos y palabras de un pueblo, conectados en un grafo. Cada respuesta cita su fuente.</p>'
                f'<div class="cifras">{datos}</div></div><div class="ribete"></div></div>', unsafe_allow_html=True)
    # Streamlit baja al final cuando hay caja de chat: en la pantalla de inicio se vuelve arriba
    st.html(ARRIBA, unsafe_allow_javascript=True)


def mostrar_ruta():
    """Las cuatro piezas del conocimiento, debajo de las sugerencias."""
    ruta = "".join(f'<div class="paso-ruta" style="animation-delay:{.12 * n}s">'
                   f'<i style="animation-delay:{.5 * n}s">{i}</i><b>{t}</b><span>{d}</span></div>'
                   for n, (i, t, d) in enumerate(RUTA))
    st.markdown(f'<div class="ruta">{ruta}</div>', unsafe_allow_html=True)
