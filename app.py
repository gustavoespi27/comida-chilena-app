
import json
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st
import onnxruntime as ort
from PIL import Image, UnidentifiedImageError

BASE_DIR = Path(__file__).resolve().parent
CLASES_ESPERADAS = ["cazuela", "chacarero", "completo", "empanada", "humitas",
                    "mote_con_huesillo", "pastel_de_choclo", "sopaipilla"]

st.set_page_config(page_title="Clasificador de comida chilena", page_icon="🥟")
st.title("Clasificador de comida chilena")
st.write("Sube una foto de un plato típico y el modelo (MobileNetV2, exportado a ONNX) "
         "indicará cuál de estos 8 platos es: cazuela, chacarero, completo, empanada, "
         "humitas, mote con huesillo, pastel de choclo o sopaipilla.")

@st.cache_resource
def cargar_modelo():
    return ort.InferenceSession(str(BASE_DIR / "modelo_cnn.onnx"),
                                providers=["CPUExecutionProvider"])

@st.cache_data
def cargar_metadatos():
    with open(BASE_DIR / "class_names.json", encoding="utf-8") as archivo:
        clases = json.load(archivo)
    with open(BASE_DIR / "model_contract.json", encoding="utf-8") as archivo:
        contrato = json.load(archivo)
    if clases != CLASES_ESPERADAS or contrato["clases"] != clases:
        raise ValueError("El orden de las clases no coincide con el NB05.")
    if contrato["input_shape"] != [1, 224, 224, 3]:
        raise ValueError("El tamaño de entrada debe ser 224 × 224 RGB.")
    return clases, contrato

def nombre_bonito(clase):
    return clase.replace("_", " ").capitalize()

try:
    session = cargar_modelo()
    class_names, contrato = cargar_metadatos()
    entrada_info = session.get_inputs()[0]
    salida_info = session.get_outputs()[0]
    if list(entrada_info.shape[1:]) != [224, 224, 3] or salida_info.shape[-1] != len(class_names):
        raise ValueError("La forma del modelo ONNX es incompatible con el contrato.")
except Exception as exc:
    st.error(f"No se pudo cargar el modelo o sus metadatos: {exc}")
    st.stop()

def predecir(imagen):
    # Contrato del NB07: RGB -> 224 x 224 (bilineal) -> float32 de 0 a 255.
    # NO se divide entre 255: el modelo aplica preprocess_input de MobileNetV2 por dentro.
    imagen = imagen.convert("RGB").resize((224, 224), Image.BILINEAR)
    x = np.asarray(imagen, dtype=np.float32)[None, ...]
    probs = session.run([salida_info.name], {entrada_info.name: x})[0][0]
    indice = int(np.argmax(probs))
    return indice, float(probs[indice]), probs

archivo = st.file_uploader("Selecciona una foto PNG o JPG", type=["png", "jpg", "jpeg"])
if archivo is not None:
    try:
        imagen = Image.open(archivo)
        imagen.load()
        st.image(imagen, caption="Imagen seleccionada", width="stretch")
    except (UnidentifiedImageError, OSError, ValueError):
        st.error("El archivo no es una imagen válida.")
        st.stop()

    if st.button("Clasificar", type="primary"):
        indice, confianza, probabilidades = predecir(imagen)
        st.subheader("Resultado")
        st.write(f"**Plato predicho:** {nombre_bonito(class_names[indice])}")
        st.write(f"**Confianza:** {confianza:.2%}")
        if confianza < 0.60:
            st.warning("Confianza inferior al 60 %: interpreta el resultado con cautela.")
        tabla = pd.DataFrame({"Plato": [nombre_bonito(c) for c in class_names],
                              "Probabilidad": probabilidades})
        st.subheader("Probabilidades por plato")
        st.dataframe(tabla.sort_values("Probabilidad", ascending=False),
                     hide_index=True, width="stretch")
        st.bar_chart(tabla.set_index("Plato")["Probabilidad"])
        st.caption("La confianza softmax no garantiza que la predicción sea correcta. "
                   "El modelo solo conoce estos 8 platos: cualquier otra foto será "
                   "clasificada igual como uno de ellos.")
