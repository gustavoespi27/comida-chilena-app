# Pebre, catador de comida chilena

Guía de comida chilena para turistas, hecha con **Streamlit** y **ONNX Runtime**. Se sube o se saca
una foto, o se busca por nombre, y la app dice qué plato es, cuántas calorías tiene, qué suele llevar,
de qué zona es y dónde buscarlo. Está en español, inglés y portugués.

Reconoce **101 comidas y tragos por foto** y conoce **92 más por nombre**, de los que no se
encontraron suficientes fotos confiables para entrenar. Si la foto no es de ninguno, lo dice en vez
de inventar un plato.

| Sección | Por foto | Solo por nombre |
|---|---|---|
| 🍲 Guisos y cazuelas | Ajiaco, Carbonada, Cazuela, Charquicán, Cochayuyo, Guatitas, Lentejas, Pantrucas, Pastel de choclo, Pastel de papas, Pollo arvejado, Porotos con riendas, Porotos granados, Tomaticán, Valdiviano | Calapurca, Papas con mote, Estofado de San Juan, Chairo, Patasca, Picante de conejo, Picante de guatitas y patitas, Guiso de quínoa, Locro de zapallo, Korri de yuyo, Porotos con mazamorra, Cazuela nogada, Cazuela de cordero con luche, Cazuela de vacuno, Cazuela de ave, Cazuela de pava con chuchoca, Chupe de guatitas, Charquicán de cochayuyo |
| 🥩 Carnes y parrilla | Anticuchos, Arrollado huaso, Asado, Bistec a lo pobre, Cordero al palo, Costillar de cerdo, Pernil, Plateada, Prietas, Zapallitos rellenos | Lengua nogada, Niños envueltos, Asado de llamo, Chunchules, Longaniza de Chillán, Malaya, Charqui, Chicharrones, Ciervo o jabalí al estilo del sur, Pollo a lo pobre |
| 🐟 Del mar | Caldillo de congrio, Camarones al pil pil, Cancato, Centolla, Ceviche, Choritos, Curanto, Empanada de mariscos, Erizos, Locos con mayo, Machas a la parmesana, Mariscal, Paila marina, Pastel de jaiba, Pescado frito | Piure, Picorocos, Almejas a la parmesana o al matico, Ostras chilenas, Ostiones a la parmesana, Chupe de locos, Salmón a la mantequilla, Pescado a la margarita, Pulmay, Tunu ahi, Umu rapanui, Ceviche rapanui, Empanada de loco, Empanada de macha, Empanada de camarón queso, Empanada de jaiba, Ceviche de salmón, Ceviche mixto, Ceviche de cochayuyo, Chupe de jaiba, Chupe de centolla, Chupe de mariscos, Salmón a lo pobre |
| 🥪 Completos y sánguches | As, Barros Jarpa, Barros Luco, Chacarero, Choripán, Churrasco (otras combinaciones), Churrasco a lo pobre, Churrasco italiano, Completo dinámico, Completo italiano, Completo tradicional, Lomito, Sánguche de mechada | Sánguche de potito, Ave palta, Ave pimentón, Aliado, Sánguche de pescado frito, Pan con palta, Lomito italiano, Lomito completo |
| 🍟 Para compartir y entradas | Chorrillana, Crudos, Digüeñes, Ensalada chilena, Palta reina, Papas rellenas, Pebre, Pichanga, Salpicón | Chancho en piedra, Salchipapas, Ensalada de apio con palta, Queso de cabeza, Queso de cabra, Merkén |
| 🥟 Empanadas, panes y masas | Catuto, Chapalele, Dobladitas, Empanada de pino, Empanada de queso, Hallulla, Humitas, Marraqueta, Milcao, Pan amasado, Sopaipilla, Tortilla de rescoldo | Chochoca, Churrascas, Pan de huevo, Sopaipilla sureña, Empanada napolitana, Empanada de champiñón y queso |
| 🍰 Dulces y postres | Alfajores, Arroz con leche, Berlín, Brazo de reina, Calzones rotos, Chilenitos, Chumbeque, Cuchuflís, Empolvados, Kuchen, Leche asada, Leche nevada, Mote con huesillo, Pan de pascua, Panqueques con manjar, Picarones, Pie de limón, Sopaipillas pasadas, Sémola con leche, Torta de mil hojas, Torta tres leches | Po'e, Torta curicana, Torta panqueque naranja, Lúcuma manjar, Príncipes y dulces de La Ligua, Murta con membrillo, Calafate, Kuchen de nuez, Kuchen de manzana, Kuchen de frambuesa, Kuchen de quesillo |
| 🍹 Tragos y bebidas | Borgoña, Cola de mono, Melón con vino, Pisco sour, Terremoto, Vino navegado | Piscola, Chicha, Pipeño, Jote, Fan schop, Licor de oro, Muday, Ulpo y harina tostada, Mate, Mango sour |

Nació como proyecto del curso *Machine Learning 2026* (INACAP), con una MobileNetV2 y 8 platos.
Notebooks y dataset original: https://github.com/gustavoespi27/comida-chilena-cnn

## Cómo funciona

1. **SigLIP 2** (`google/siglip2-base-patch16-224`, Google, licencia Apache 2.0) resume la foto en
   768 números. No se reentrena; sus pesos van comprimidos a 8 bits (coseno 0,9997 con el original).
   La mira dos veces, entera y de cerca, y promedia las dos opiniones.
2. Un **clasificador lineal propio** reparte el 100 % entre los 101 platos y una clase más, *ajena*,
   entrenada con otras comidas (pizza, sushi, hamburguesas...) y cosas que no son comida.

| Condición | Veredicto |
|---|---|
| P(ajena) llega a su umbral | no es del menú (no sugiere ningún plato) |
| el plato favorito pasa el umbral "segura" | seguro |
| es de una familia de platos parecidos, pero no está claro cuál | dice la familia y hacia cuál se inclina |
| lo demás | dudoso, con las 3 opciones más probables |

Los umbrales están en `modelo/evaluacion.json` y salen de validación cruzada: rechazar como máximo 2 % de
los platos reales, y equivocarse de plato al responder "seguro" en 1 % de las fotos como máximo
(2 % en los platos de una familia, que tienen su propio umbral).

### Familias de platos parecidos

Hay platos que en una foto casi no se distinguen. Si la app no está segura del tipo, responde con la
familia: completos, sánguches, sopaipillas (secas y pasadas), panes (hallulla, amasado, tortilla de
rescoldo), sopas (ajiaco, carbonada, valdiviano), sopas marinas (caldillo, mariscal, paila marina),
dulces con manjar (alfajores, chilenitos, empolvados), postres de leche (leche asada, sémola) y empanadas.

### Empanadas y otras variantes

Por fuera, una empanada de pino, una de queso y una de mariscos pueden ser idénticas. Un segundo clasificador,
chico, revisa si en la foto **se ve el relleno**. Si no se ve, la app responde "una empanada", pide abrirla y
no asegura qué lleva. En fotos que no vio al entrenar reconoció el 99 % de 117 empanadas abiertas y el 95 % de
152 cerradas (su límite se eligió con esas mismas fotos, así que en la práctica puede ser algo menos).

Con cualquier empanada, además, avisa lo que podría llevar según el local (mariscos, lácteos, carne) y deja
**elegir el relleno** para ver su ficha: pino, queso, mariscos, loco, macha, camarón queso, jaiba, napolitana o
champiñón. Por foto solo distingue pino, queso y mariscos: no sabe si el marisco es loco, macha o jaiba.

Lo mismo sirve para otras variantes que la foto no aclara: cazuela de ave o de vacuno, kuchen de nuez o de
manzana, ceviche de pescado o mixto. En el catálogo, cada una indica su plato base en `variante_de`.

### Datos para el turista

Están en `pebre/datos/catalogo.json`. Las calorías son **rangos estimados** para una porción habitual, no mediciones,
y los ingredientes son los de la receta tradicional: con alergias hay que preguntar en el local.
Lo que un plato lleva según la versión va aparte ("a veces lleva") y también cuenta al buscar "sin gluten". "Dónde
buscarlo" indica la zona, el tipo de local y un enlace a Google Maps; no recomienda locales específicos.

### Cómo se separan los sánguches

| Tipo | Pan | Lo que lo define |
|---|---|---|
| Completo italiano | de completo | vienesa, tomate, palta y mayo |
| Completo dinámico | de completo | vienesa, palta y además chucrut o salsa americana |
| Completo tradicional | de completo | vienesa, tomate, chucrut o americana, sin palta |
| As | de completo | carne picada en vez de vienesa |
| Churrasco italiano | redondo o marraqueta | vacuno, tomate, palta y mayo |
| Chacarero | redondo o marraqueta | porotos verdes, tomate y ají verde |
| Lomito | redondo | cerdo |
| Barros Luco / Barros Jarpa | redondo o molde | queso derretido con carne / con jamón |
| Churrasco a lo pobre | redondo | huevo y cebolla fritos |
| Churrasco (otras combinaciones) | redondo o marraqueta | vacuno con otro relleno |

Sus fotos se etiquetaron una por una mirando los ingredientes (`scripts/etiquetas_sandwiches.json`),
porque el nombre con que aparecen en la web no es confiable.

## Resultados

Se entrenó con 5.731 fotos de platos y 2.757 fotos ajenas. En cada prueba se apartó cerca del 20 % de
las fotos de platos (unas 1.146) y unas 800 ajenas. Las fotos casi iguales o de la misma página web
quedan siempre en el mismo lado. Se repitió con cinco divisiones distintas:

| Medida | Promedio | Peor | Mejor |
|---|---|---|---|
| Acierta el plato exacto (101 opciones) | 93,4 % | 92,6 % | 94,1 % |
| El plato está entre las 3 primeras opciones | 99,2 % | 98,9 % | 99,4 % |
| Platos reales rechazados por error | 1,8 % | 2,4 % | 1,3 % |
| Responde "seguro" y se equivoca de plato | 1,3 % | 1,4 % | 1,2 % |
| Fotos ajenas rechazadas | 94,5 % | 90,2 % | 96,0 % |
| Fotos ajenas aceptadas como seguras | 2,5 % | 5,3 % | 1,3 % |
| **Platos de una familia:** acierta la familia | 99,2 % | 98,8 % | 99,5 % |
| **Platos de una familia:** acierta el tipo exacto | 88,5 % | 87,5 % | 89,7 % |
| **Platos de una familia:** "seguro" y equivocado | 2,3 % | 2,8 % | 1,8 % |

Con 200 fotos de prueba deterioradas a propósito (95 % de acierto sin deteriorar), acertó entre 86 % y 94 %
con poca o mucha luz, giradas, de cerca o de lejos, 88 % muy comprimidas, 78 % desenfocadas y 69 % muy
movidas. En las desenfocadas y movidas respondió "seguro" y se equivocó en 0,5 %: casi siempre duda y explica
qué tiene la foto.

El modelo publicado se reentrena con todas las fotos. Las fotos de ejemplo de la app son parte del
entrenamiento: sirven de demostración, no de prueba.

## Archivos

- `app.py`: pantalla de Streamlit. `api.py`: la misma funcionalidad como API HTTP, para una app de celular.
- `pebre/`: toda la lógica, sin pantalla ni red. `pebre/datos/catalogo.json`: textos y datos de cada plato.
- `modelo/motor_siglip2.onnx`: SigLIP 2 comprimido (103 MB). No cambia al agregar platos.
- `modelo/clasificador_platos.npz`: pesos del clasificador y características de las fotos de entrenamiento.
- `modelo/class_names.json`, `modelo/evaluacion.json`: platos en orden, umbrales y resultados.
- `miniaturas/`, `ejemplos/`: fotos del dataset original de 8 platos. Las fotos de los platos
  nuevos no se publican: vienen de la web y se usaron solo para entrenar, con fines académicos.
- `datos/`: se crea sola y guarda las opiniones ("¿Acerté?"), sin fotos ni datos personales. En Streamlit Cloud
  se borra cada vez que la app se reinicia.

## Ejecutar localmente

```bash
pip install -r requirements.txt
streamlit run app.py
```

La API: `pip install -r requirements-api.txt` y `uvicorn api:app`; se prueba en http://127.0.0.1:8000/docs.

## Probar desde el celular en la misma red wifi

```bash
streamlit run app.py
```

Streamlit muestra una *Network URL* (por ejemplo `http://192.168.1.20:8501`): ábrela en el
celular conectado al mismo wifi. Por `http` el navegador del celular bloquea la cámara
integrada de la app, pero el botón **Subir foto** igual deja sacar la foto con la cámara.
Si no carga, hay que permitir Python en el firewall de Windows.

## Despliegue

En https://share.streamlit.io: entrar con GitHub → *Create app* → repositorio
`gustavoespi27/comida-chilena-app`, rama `main`, archivo `app.py` → *Deploy*. Queda una
dirección `https://….streamlit.app` con HTTPS, que funciona en el celular con cámara.

La app está pensada para celular: en pantallas angostas el veredicto va antes que la foto,
los ejemplos son botones grandes y la carta se recorre por secciones.

## Limitaciones

- Las fotos de entrenamiento y de prueba vienen de internet. Falta medirlo con fotos propias de celular.
- Lo más difícil: el churrasco con otras combinaciones (acierta 48 %), el completo dinámico (64 %), el
  valdiviano (71 %), el ajiaco (77 %), la empanada de mariscos (78 %) y la hallulla (80 %).
- El as tiene solo 23 fotos y el dinámico 25: son los que más ganarían con fotos nuevas. Se buscaron más
  del dinámico en la web y no apareció ninguna clara.
- Algunas comidas extranjeras casi iguales pasan como del menú: un panettone como pan de pascua, unos
  tamales como humitas o una crème brûlée como leche asada.
- Los datos de turismo son conocimiento general: falta que los revise alguien de cocina o nutrición.
