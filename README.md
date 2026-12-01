# Clasificador de comida chilena

Aplicación web con **Streamlit** y **ONNX Runtime** que clasifica fotos de 8 platos
típicos chilenos: cazuela, chacarero, completo, empanada, humitas, mote con huesillo,
pastel de choclo y sopaipilla.

Proyecto del curso *Machine Learning 2026* (INACAP). Notebooks y dataset:
https://github.com/gustavoespi27/comida-chilena-cnn

## Origen del modelo

- **NB05:** entrenamiento con *Transfer Learning* (MobileNetV2 preentrenada en ImageNet
  + *fine-tuning* de las últimas 30 capas), 1.074 fotos, división 80/20 con semilla 42.
- **NB07:** exportación del modelo original a ONNX y verificación contra Keras.
- **NB08:** esta aplicación y su despliegue.

## Contrato de inferencia

Imagen RGB, redimensionada a 224 × 224 (bilineal), tensor float32 con valores de 0 a 255
(**sin dividir entre 255**: el modelo aplica `preprocess_input` de MobileNetV2 por dentro).
Orden de las salidas: `cazuela`, `chacarero`, `completo`, `empanada`, `humitas`,
`mote_con_huesillo`, `pastel_de_choclo`, `sopaipilla`.

## Archivos

- `app.py`: interfaz e inferencia.
- `modelo_cnn.onnx`: MobileNetV2 exportada desde el NB07.
- `class_names.json`: platos y su orden.
- `model_contract.json`: contrato de entrada.
- `requirements.txt`: bibliotecas de ejecución.

## Ejecutar localmente

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Despliegue

Subir estos archivos a un repositorio GitHub y seleccionar `app.py`
como archivo principal en Streamlit Community Cloud.

## Limitaciones

- El modelo solo conoce estos 8 platos: cualquier otra foto se clasificará igual como uno de ellos.
- Se entrenó con fotos de internet; puede fallar con fotos muy distintas (mala luz, plato a medio comer).
- La confianza softmax no garantiza exactitud.
