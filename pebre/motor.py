"""Reconoce el plato de una foto. No sabe de idiomas, pantallas ni fichas.

SigLIP 2 (congelado) resume la foto en 768 números y un clasificador lineal propio reparte la
probabilidad entre los platos y una opción más: "ajena" (otras comidas y cosas que no son comida).
"""
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort

from .decision import decidir
from .imagenes import a_rgb, centro, preparar

MODELO = Path(__file__).resolve().parent.parent / "modelo"


class ModeloInvalido(RuntimeError):
    """Los archivos del modelo no calzan entre sí o con el catálogo."""


@dataclass(frozen=True)
class Prediccion:
    estado: str                 # "segura", "familia", "dudosa" o "ajena"
    plato: str                  # el más probable; en "familia", el más probable de esa familia
    familia: str                # solo si el estado es "familia"
    probabilidades: np.ndarray  # una por plato; suman 1 menos `ajena`
    ajena: float                # probabilidad de no ser ningún plato del menú
    vecino: str                 # "plato/archivo.jpg" de la foto de entrenamiento más parecida
    tapado: bool = False        # el plato depende del relleno y en la foto no se ve


class Motor:
    def __init__(self, familias, por_dentro=(), carpeta=MODELO):
        """familias: {id: platos parecidos}. por_dentro: ids de las que solo se distinguen por el relleno."""
        carpeta = Path(carpeta)
        self.clases = json.loads((carpeta / "class_names.json").read_text(encoding="utf-8"))
        self.info = json.loads((carpeta / "evaluacion.json").read_text(encoding="utf-8"))
        self.umbrales = self.info["umbrales"]
        faltan = {c for cs in familias.values() for c in cs} - set(self.clases)
        if faltan:
            raise ModeloInvalido(f"El modelo no conoce estos platos: {', '.join(sorted(faltan))}")
        self.familias = {f: [self.clases.index(c) for c in cs] for f, cs in familias.items()}
        self.por_dentro = {c: f for f in por_dentro for c in familias[f]}
        pesos = (carpeta / "clasificador_platos.npz").read_bytes()
        self.version = hashlib.sha256(pesos + json.dumps(self.umbrales, sort_keys=True).encode()).hexdigest()[:12]
        with np.load(carpeta / "clasificador_platos.npz") as z:
            self.pesos, self.sesgo = z["pesos"], z["sesgo"]
            self.referencia = z["referencia"].astype(np.float32)
            self.archivos = z["archivos"].tolist()
            self.relleno, self.sesgo_relleno = z["relleno"], float(z["sesgo_relleno"])
        if self.pesos.shape != (len(self.clases) + 1, self.referencia.shape[1]):
            raise ModeloInvalido("class_names.json y clasificador_platos.npz no coinciden: "
                                 "ejecuta scripts/entrenar_motor.py.")
        opciones = ort.SessionOptions()
        opciones.enable_cpu_mem_arena = False  # menos memoria, para servidores chicos
        self.sesion = ort.InferenceSession(str(carpeta / "motor_siglip2.onnx"), opciones,
                                           providers=["CPUExecutionProvider"])

    def resumir(self, imagen):
        """768 números por cada mirada a la foto: entera y de cerca."""
        imagen = a_rgb(imagen)
        return np.stack([self.sesion.run(None, {"imagen": preparar(v)})[0][0] for v in (imagen, centro(imagen))])

    def analizar(self, imagen):
        return self.predecir(self.resumir(imagen))

    def predecir(self, f):
        """Promedia lo que opina de cada mirada (una fila de `f` por mirada)."""
        f = np.atleast_2d(f)
        z = (f @ self.pesos.T + self.sesgo).mean(0)
        p = np.exp(z - z.max())
        p /= p.sum()
        estados, platos, nombres = decidir(p, self.umbrales, self.familias)
        estado, plato, familia = str(estados[0]), self.clases[int(platos[0])], str(nombres[0])
        tapado = estado != "ajena" and plato in self.por_dentro and self.relleno_visible(f) < self.umbrales["relleno"]
        if tapado and estado == "segura":  # por fuera todas se parecen: asegurar el relleno sería adivinar
            estado, familia = "familia", self.por_dentro[plato]
        return Prediccion(estado, plato, familia, p[:-1], float(p[-1]),
                          self.archivos[int((self.referencia @ f[0]).argmax())], tapado)

    def relleno_visible(self, f):
        """Probabilidad de que en la foto de una empanada se vea lo que lleva dentro."""
        return float(1 / (1 + np.exp(-(np.atleast_2d(f) @ self.relleno + self.sesgo_relleno).mean())))
