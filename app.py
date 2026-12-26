"""Pantalla de Pebre (Streamlit). Solo muestra lo que responde pebre.servicio."""
import hashlib
import os
from html import escape
from pathlib import Path

import streamlit as st

from pebre.catalogo import IDIOMAS
from pebre.imagenes import FORMATOS, abrir, a_rgb
from pebre.motor import MODELO
from pebre.opiniones import NINGUNO, Opiniones
from pebre.servicio import ImagenInvalida, Pebre, error

BASE = Path(__file__).resolve().parent
st.set_page_config(page_title="Pebre · catador de comida chilena", page_icon="🌶️",
                   layout="wide", initial_sidebar_state="auto")

st.html("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,800&display=swap');
h1, h2, h3, .pebre-titulo { font-family: 'Fraunces', Georgia, serif !important; }
.pebre-hero { padding: 1.2rem 1.5rem; border-radius: 18px; margin-bottom: 1rem;
  background: linear-gradient(120deg, #C8102E 0%, #E0592A 55%, #F2B705 100%); color: #FFF8EC; }
.pebre-hero h1 { color: #FFF8EC !important; margin: 0; font-size: 2.4rem; }
.pebre-hero p { margin: .3rem 0 0; font-size: 1.05rem; opacity: .95; }
.veredicto { border-radius: 16px; padding: 1.1rem 1.3rem; margin-bottom: .8rem; }
.veredicto .grande { font-family: 'Fraunces', Georgia, serif; font-size: 2rem; font-weight: 800; line-height: 1.1; }
.veredicto .frase { font-size: 1.1rem; margin-top: .35rem; }
.v-segura { background: #E8F4E4; border-left: 8px solid #2E7D32; }
.v-dudosa, .v-familia { background: #FFF3D6; border-left: 8px solid #E0A200; }
.v-ajena  { background: #FDE5E5; border-left: 8px solid #C8102E; }
.barra { display: flex; align-items: center; gap: .6rem; margin: .25rem 0; }
.barra .nom { width: 9.5rem; font-size: .95rem; }
.barra .fondo { flex: 1; background: #F1E4CC; border-radius: 99px; height: 14px; overflow: hidden; }
.barra .relleno { height: 100%; border-radius: 99px; background: #C8102E; }
.barra .val { width: 3.6rem; text-align: right; font-variant-numeric: tabular-nums; }
.datos { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: .6rem; margin: .3rem 0 .5rem; }
.dato { background: #F6E7CF; border-radius: 14px; padding: .6rem .8rem; }
.dato b { display: block; font-size: .8rem; opacity: .75; font-weight: 600; }
.dato span { font-size: 1rem; font-weight: 600; line-height: 1.25; display: block; }
[data-testid="stMain"] [data-testid="stImage"] img { max-height: 420px; object-fit: contain; }
/* Celular: todo en una columna, textos y márgenes más compactos */
@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"] { padding: 4.2rem .8rem 3rem; }
  .pebre-hero { padding: .9rem 1rem; border-radius: 14px; }
  .pebre-hero h1 { font-size: 1.55rem; }
  .pebre-hero p { font-size: .92rem; }
  .veredicto { padding: .9rem 1rem; }
  .veredicto .grande { font-size: 1.55rem; }
  .veredicto .frase { font-size: 1rem; }
  .barra .nom { width: 7.6rem; font-size: .85rem; }
  .datos { grid-template-columns: repeat(2, 1fr); gap: .5rem; }
  .dato span { font-size: .92rem; }
  [data-testid="stMain"] [data-testid="stImage"] img { max-height: 240px; }
  /* El veredicto va antes que la foto: es lo primero que se quiere ver */
  .st-key-resultado [data-testid="stHorizontalBlock"] { flex-direction: column-reverse; }
}
</style>
""")


def huella():
    """Cambia cuando cambia el código o el modelo: así Streamlit no sigue usando los objetos anteriores."""
    archivos = [*(BASE / "pebre").rglob("*.py"), *(BASE / "pebre").rglob("*.json"), *MODELO.glob("*.*")]
    return tuple(sorted((str(a), a.stat().st_mtime_ns) for a in archivos))


@st.cache_resource(max_entries=1, show_spinner="Preparando la cocina…")
def cargar(_huella):
    return Pebre(opiniones=Opiniones(os.environ.get("PEBRE_OPINIONES", BASE / "datos" / "opiniones.db")))


def identificar(foto, idioma, version, contenido):
    """Guarda la última respuesta de esta visita: elegir una variante u opinar no obliga a mirar la foto otra vez."""
    clave = (foto, idioma, version)
    if st.session_state.get("respuesta", (None,))[0] != clave:
        st.session_state["respuesta"] = (clave, pebre.identificar(contenido, idioma))
    return st.session_state["respuesta"][1]


try:
    pebre = cargar(huella())
except Exception as exc:
    st.error(f"No se pudo cargar el modelo o sus archivos: {exc}")
    st.stop()

INFO = pebre.informacion()
CON_FOTO = [c for c in pebre.catalogo.por_foto if (BASE / "ejemplos" / f"{c}.jpg").exists()]


def t(*textos):
    """El texto en el idioma elegido: español, inglés o portugués."""
    return textos[IDIOMAS.index(idioma)]


def nombres(ingredientes):
    return ", ".join(i["nombre"] for i in ingredientes)


def ficha(f, titulo=False):
    """Qué es, calorías, qué lleva y dónde probarlo."""
    if titulo:
        st.markdown(f"#### {f['emoji']} {f['nombre']}")
    st.write(f"{f['descripcion']} {f['dato']}")
    k = f["calorias"]
    datos = [(t("🔥 Calorías aprox.", "🔥 Approx. calories", "🔥 Calorias aprox."), f"{k['min']}–{k['max']} kcal {k['porcion']}"),
             (t("🧾 Suele llevar", "🧾 Usually contains", "🧾 Costuma levar"),
              nombres(f["contiene"]).capitalize() or t("Sin alérgenos principales", "No major allergens listed", "Sem alérgenos principais")),
             (t("📍 Típico de", "📍 Typical of", "📍 Típico de"), f["zona"]),
             (t("🍴 Búscalo en", "🍴 Look for it in", "🍴 Procure em"), f["donde"].capitalize())]
    if f["puede_llevar"]:
        datos.insert(2, (t("⚠️ A veces lleva", "⚠️ Sometimes contains", "⚠️ Às vezes leva"), nombres(f["puede_llevar"]).capitalize()))
    st.html('<div class="datos">' + "".join(
        f'<div class="dato"><b>{escape(a)}</b><span>{escape(b)}</span></div>' for a, b in datos) + "</div>")
    st.link_button(t("🗺️ Buscar dónde comerlo cerca", "🗺️ Find it near me", "🗺️ Encontrar perto de mim"), f["mapa"])
    if f["aviso_alcohol"]:
        st.caption(f["aviso_alcohol"])


def lista(fichas):
    st.caption(fichas[0]["aviso"])
    for f in fichas:
        with st.expander(f"{f['emoji']} {f['nombre']}"):
            if f["id"] in CON_FOTO:
                st.image(str(BASE / "ejemplos" / f"{f['id']}.jpg"), width=320)
            elif not f["por_foto"]:
                st.caption(t("📖 Solo está en mi catálogo: todavía no lo reconozco por foto.",
                             "📖 Catalog only: I can't recognize it from a photo yet.", "📖 Só está no meu catálogo: ainda não reconheço por foto."))
            ficha(f)


def barras(candidatos):
    st.html("".join(
        f'<div class="barra"><span class="nom">{c["emoji"]} {escape(c["nombre"])}</span>'
        f'<span class="fondo"><span class="relleno" style="width:{c["probabilidad"]*100:.1f}%;display:block"></span></span>'
        f'<span class="val">{c["probabilidad"]:.0%}</span></div>' for c in candidatos))


def opinar(r, elegido):
    """Pregunta si acertó. Solo se guarda la respuesta, nunca la foto."""
    st.markdown(t("**¿Acerté?**", "**Did I get it right?**", "**Acertei?**"))
    ids = sorted(pebre.catalogo.platos, key=lambda c: pebre.catalogo.platos[c].nombre)
    sugerido = r["plato"] and r["plato"]["id"]
    with st.form("opinion", border=False):
        correcto = st.selectbox(
            t("El plato era", "The dish was", "O prato era"), [NINGUNO, *ids], index=ids.index(elegido) + 1 if elegido else 0,
            format_func=lambda c: t("Ninguno de tu carta", "None on your menu", "Nenhum do seu cardápio") if c == NINGUNO else pebre.catalogo.platos[c].nombre)
        if st.form_submit_button(t("Enviar", "Send", "Enviar")):
            pebre.opinar(r["estado"], sugerido, correcto)
            st.success(t("¡Gracias! Con eso aprendo.", "Thank you! That helps me learn.", "Obrigado! Assim eu aprendo."))
    st.caption(t("Tu foto no se guarda.", "Your photo is not stored.", "Sua foto não é guardada."))


idioma = st.radio("Idioma / Language", IDIOMAS, horizontal=True, label_visibility="collapsed", key="idioma",
                  format_func={"es": "Español", "en": "English", "pt": "Português"}.get)

# ---------- Barra lateral: quién es y qué tan bueno es ----------
with st.sidebar:
    st.markdown(t("### 🌶️ Hola, soy Pebre", "### 🌶️ Hi, I'm Pebre", "### 🌶️ Oi, eu sou o Pebre"))
    fotos, prueba = f"{INFO['fotos']:,}", INFO["prueba"]
    st.write(t(f"Probé **{fotos.replace(',', '.')} fotos** de comida chilena y aprendí a reconocer {INFO['platos_por_foto']} platos. "
               f"En mi catálogo hay {INFO['platos']} para consultar por nombre. "
               "Si me muestras otra cosa, te lo voy a decir.",
               f"I studied **{fotos} photos** of Chilean food and learned to recognize {INFO['platos_por_foto']} dishes. "
               f"You can look up {INFO['platos']} by name. If you show me something else, I'll tell you.",
               f"Provei **{fotos.replace(',', '.')} fotos** de comida chilena e aprendi a reconhecer {INFO['platos_por_foto']} pratos. "
               f"No meu catálogo há {INFO['platos']} para consultar por nome. Se você me mostrar outra coisa, eu aviso."))
    st.markdown(t("#### Sobre el modelo", "#### About the model", "#### Sobre o modelo"))
    st.caption(t(f"SigLIP 2 (Google, licencia Apache 2.0) con un clasificador propio. En "
                 f"{prueba['platos']} fotos de prueba que no vio al entrenar acertó el plato en "
                 f"{prueba['accuracy']:.1%}, y rechazó {prueba['ajenas_rechazadas']:.1%} de "
                 f"{prueba['ajenas']} fotos ajenas. Entre platos muy parecidos (completos, sánguches, panes, sopas…) acertó el exacto en "
                 f"{prueba['tipos_accuracy']:.0%} de {prueba['tipos']} fotos.",
                 f"SigLIP 2 (Google, Apache 2.0) with a custom classifier. On {prueba['platos']} unseen test photos "
                 f"it named the right dish {prueba['accuracy']:.1%} of the time, and it rejected "
                 f"{prueba['ajenas_rechazadas']:.1%} of {prueba['ajenas']} unrelated photos.",
                 f"SigLIP 2 (Google, licença Apache 2.0) com um classificador próprio. Em {prueba['platos']} fotos de teste que não viu "
                 f"no treino, acertou o prato em {prueba['accuracy']:.1%}, e rejeitou {prueba['ajenas_rechazadas']:.1%} de "
                 f"{prueba['ajenas']} fotos que não são do cardápio."))

# ---------- Encabezado ----------
st.html(f"""<div class="pebre-hero"><h1>🌶️ {t("Pebre, catador de comida chilena", "Pebre, your Chilean food guide", "Pebre, seu guia de comida chilena")}</h1>
<p>{t(f"Muéstrame un plato y te digo qué es, cuántas calorías tiene y dónde probarlo. Conozco {INFO['platos_por_foto']} por foto y {INFO['platos']} por nombre.",
      f"Show me a dish and I'll tell you what it is, its calories and where to try it. I know {INFO['platos_por_foto']} by photo and {INFO['platos']} by name.",
      f"Mostre um prato e eu digo o que é, quantas calorias tem e onde provar. Conheço {INFO['platos_por_foto']} por foto e {INFO['platos']} por nome.")}</p></div>""")

MODOS = {"subir": ("📁 Subir foto", "📁 Upload", "📁 Enviar foto"), "camara": ("📷 Cámara", "📷 Camera", "📷 Câmera"),
         "buscar": ("🔎 Buscar", "🔎 Search", "🔎 Buscar"), "ejemplo": ("🍽️ Un ejemplo", "🍽️ Example", "🍽️ Um exemplo")}
origen = st.segmented_control(t("¿Qué quieres hacer?", "What would you like to do?", "O que você quer fazer?"), list(MODOS), default="subir",
                              format_func=lambda m: t(*MODOS[m]))
contenido = None
if origen == "subir":
    archivo = st.file_uploader(t("Foto del plato (JPG, PNG, JFIF, WEBP, HEIC…)", "Photo of the dish (JPG, PNG, WEBP, HEIC…)", "Foto do prato (JPG, PNG, WEBP, HEIC…)"),
                               type=list(FORMATOS), key="foto",
                               help=t("En el celular, este botón también deja sacar la foto con la cámara trasera.",
                                      "On a phone, this button can also open the rear camera.", "No celular, este botão também abre a câmera traseira."))
    contenido = None if archivo is None else archivo.getvalue()
elif origen == "camara":
    foto = st.camera_input(t("Saca una foto al plato", "Take a photo of the dish", "Tire uma foto do prato"))
    contenido = None if foto is None else foto.getvalue()
elif origen == "ejemplo":
    elegido = st.pills(t("Elige un plato", "Pick a dish", "Escolha um prato"), CON_FOTO, default=CON_FOTO[0],
                       format_func=lambda c: f"{pebre.catalogo.platos[c].emoji} {pebre.catalogo.platos[c].nombre}")
    contenido = (BASE / "ejemplos" / f"{elegido}.jpg").read_bytes() if elegido else None
elif origen == "buscar":
    consulta = st.text_input(t("¿Qué te gustaría probar?", "What would you like to try?", "O que você gostaria de provar?"), max_chars=80,
                             placeholder=t("cazuela, postre sin gluten, algo dulce de Chiloé…", "seafood, dessert without nuts, vegetarian…", "frutos do mar, sobremesa sem glúten, vegetariano…"))
    opciones = {i["id"]: i["nombre"].capitalize() for i in pebre.ingredientes(idioma)}
    evitar = st.pills(t("No quiero que lleve", "Leave out dishes with", "Não quero que leve"), list(opciones), selection_mode="multi",
                      format_func=opciones.get)
    if consulta.strip() or evitar:
        encontrados = pebre.buscar(consulta, evitar, idioma)
        if encontrados:
            st.markdown(t(f"**{len(encontrados)} para probar**", f"**{len(encontrados)} to try**", f"**{len(encontrados)} para provar**"))
            lista(encontrados)
        else:
            st.info(t("No tengo ese plato en mi catálogo. Prueba con otro nombre o un ingrediente.",
                      "That dish isn't in my catalog. Try another name or an ingredient.", "Não tenho esse prato no meu catálogo. Tente outro nome ou um ingrediente."))
        st.stop()

if contenido is None:
    if origen != "buscar":
        st.info(t("Sube una foto, saca una con la cámara, busca por nombre o elige un ejemplo.",
                  "Upload a photo, take one, search by name or pick an example.", "Envie uma foto, tire uma, busque por nome ou escolha um exemplo."))
    st.markdown(t("#### La carta chilena", "#### The Chilean menu", "#### O cardápio chileno"))
    carta = {s["id"]: s for s in pebre.carta(idioma)}
    seccion = st.pills(t("Elige una sección", "Pick a section", "Escolha uma seção"), list(carta), default="guisos",
                       format_func=lambda c: carta[c]["nombre"], key="categoria")
    if seccion:
        lista([pebre.plato(p["id"], idioma) for p in carta[seccion]["platos"]])
    st.stop()

huella_foto = hashlib.sha256(contenido).hexdigest()[:16]
try:
    r = identificar(huella_foto, idioma, pebre.motor.version, contenido)
except ImagenInvalida as e:
    st.error(error(e.codigo, idioma))
    st.stop()

col_foto, col_resultado = st.container(key="resultado").columns([1, 1.2], gap="large")
with col_foto:
    st.image(a_rgb(abrir(contenido)), caption=t("Tu foto", "Your photo", "Sua foto"), width="stretch")

with col_resultado:
    st.html(f'<div class="veredicto v-{r["estado"]}"><div class="grande">{escape(r["titulo"])}</div>'
            f'<div class="frase">{escape(r["mensaje"])}</div></div>')
    for consejo in r["consejos"]:
        st.markdown(f"💡 {consejo}")
    if r["plato"]:
        if r["ojo_con"]:
            st.warning(r["aviso_ojo"])
        elegido = r["plato"]["id"]
        if r["opciones"]:  # la foto no siempre alcanza para saber la variante: la persona la puede elegir
            opciones = {o["id"]: f"{o['emoji']} {o['nombre']}" for o in r["opciones"]}
            elegido = st.selectbox(t("¿Sabes cuál es? Elígelo y te muestro su ficha", "Do you know which one it is? Pick it to see its details",
                                     "Você sabe qual é? Escolha para ver a ficha"), list(opciones), format_func=opciones.get,
                                   key=f"variante-{huella_foto}")
        ficha(pebre.plato(elegido, idioma), titulo=r["estado"] != "segura" or elegido != r["plato"]["id"])
        st.caption(r["plato"]["aviso"])
        st.markdown(t("**Lo que creo, en probabilidades**", "**How sure I am**", "**Minhas probabilidades**"))
        barras(r["candidatos"])
    opinar(r, elegido if r["plato"] else None)

if idioma != "es":  # la explicación técnica está solo en español
    st.stop()

u = pebre.motor.umbrales
with st.expander("🔎 ¿Por qué lo creo?" if r["plato"] else "🔎 ¿Por qué no la reconozco?"):
    ruta = BASE / "miniaturas" / r["parecida"] if r["plato"] else None
    if ruta and ruta.exists():
        st.image(str(ruta), caption="Foto de entrenamiento más parecida")
    st.markdown(
        "1. **Miro:** SigLIP 2, una red que ya conoce millones de imágenes, resume la foto en 768 números.\n"
        f"2. **Decido:** un clasificador entrenado con mis fotos reparte el 100 % entre {INFO['platos_por_foto']} platos y "
        "una opción más: *no es de mi menú*. Esa opción la aprendí viendo pizzas, hamburguesas, sushi, "
        "perros, calles y muchas otras cosas.\n\n"
        f"A esta foto le di {r['ajena']:.1%} de *no es de mi menú*; si llega al {u['ajena']:.1%}, la descarto. Si no, y mi plato "
        f"favorito pasa el {u['segura']:.0%}, respondo seguro; si no lo pasa, digo que dudo. "
        f"A los que se parecen mucho entre sí (completos, sánguches, panes, sopas) les pido {u['segura_tipo']:.0%}. Si sé que "
        "es un completo o un pan pero no cuál, digo justo eso.")

st.caption("Pebre se equivoca: aprendió de fotos de internet, con buena luz y buen emplatado. "
           "Con otras comidas parecidas (un lomo saltado, una crème brûlée) a veces cree reconocer un "
           "plato chileno. Proyecto del curso Machine Learning 2026, INACAP.")
