"""La regla que convierte probabilidades en una respuesta. La usan la app y el entrenamiento.

  ajena     no es ningún plato del menú
  segura    es este plato
  familia   es de esta familia de platos parecidos, sin saber cuál
  dudosa    no alcanza la confianza
"""
import numpy as np

ESTADOS = ("segura", "familia", "dudosa", "ajena")


def decidir(p, umbrales, familias):
    """Decide muchas fotos a la vez.

    p: una fila por foto; una columna por plato y la última para "ajena".
    familias: {nombre: [columnas de sus platos]}.
    Devuelve tres vectores: estado, columna del plato sugerido y nombre de la familia ("" si no aplica).
    """
    p = np.atleast_2d(p)
    platos, ajena = p[:, :-1], p[:, -1]
    plato = platos.argmax(1)
    confianza = platos.max(1)
    nombres = np.array([*familias, ""])
    de_familia = [i for cols in familias.values() for i in cols]
    sumas = np.stack([platos[:, cols].sum(1) for cols in familias.values()] + [np.zeros(len(p))], 1)
    mejor = sumas.argmax(1)
    corte = np.where(np.isin(plato, de_familia), umbrales["segura_tipo"], umbrales["segura"])
    estado = np.where(ajena >= umbrales["ajena"], "ajena", np.where(
        confianza >= corte, "segura", np.where(sumas.max(1) >= umbrales["segura"], "familia", "dudosa")))
    # El tipo sugerido tiene que ser de la familia que se responde, aunque otro plato suelto tenga más.
    for i in np.where(estado == "familia")[0]:
        cols = familias[nombres[mejor[i]]]
        plato[i] = cols[int(platos[i, cols].argmax())]
    return estado, plato, np.where(estado == "familia", nombres[mejor], "")
