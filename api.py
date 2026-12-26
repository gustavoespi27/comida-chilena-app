"""API HTTP de Pebre. Solo traduce entre la red y pebre.servicio; aquí no hay reglas de negocio.

  uvicorn api:app --host 0.0.0.0 --port 8000        documentación interactiva en /docs

Variables de entorno:
  PEBRE_OPINIONES   archivo donde se guardan las opiniones (por defecto datos/opiniones.db)
  PEBRE_ORIGENES    sitios web que pueden llamar a la API, separados por coma
  PEBRE_SIMULTANEAS fotos que se analizan a la vez (por defecto 2)
"""
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated, Literal

from fastapi import FastAPI, File, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from pebre.catalogo import IDIOMAS
from pebre.imagenes import MAX_BYTES, ImagenInvalida
from pebre.opiniones import Opiniones
from pebre.servicio import NoExiste, Pebre, error

registro = logging.getLogger("pebre.api")
Idioma = Annotated[Literal["es", "en", "pt"], Query(description="Idioma de los textos")]


class Opinion(BaseModel):
    estado: Literal["segura", "familia", "dudosa", "ajena"]
    sugerido: str | None = Field(None, max_length=60, description="id del plato que sugirió Pebre")
    correcto: str = Field(max_length=60, description='id del plato que era de verdad, o "ninguno"')


def crear(pebre=None, simultaneas=None):
    """Arma la API. En las pruebas se le pasa un Pebre ya cargado."""
    turno = BoundedSemaphore(simultaneas or int(os.environ.get("PEBRE_SIMULTANEAS", 2)))

    @asynccontextmanager
    async def vida(app):
        app.state.pebre = pebre or Pebre(opiniones=Opiniones(
            os.environ.get("PEBRE_OPINIONES", Path(__file__).resolve().parent / "datos" / "opiniones.db")))
        yield

    app = FastAPI(title="Pebre", description="Reconoce comida chilena por foto.", version="1", lifespan=vida)
    origenes = [o.strip() for o in os.environ.get("PEBRE_ORIGENES", "").split(",") if o.strip()]
    if origenes:
        app.add_middleware(CORSMiddleware, allow_origins=origenes, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    def idioma_de(peticion):
        idioma = peticion.query_params.get("idioma")
        return idioma if idioma in IDIOMAS else "es"

    def falla(estado, codigo, mensaje):
        return JSONResponse({"codigo": codigo, "mensaje": mensaje}, status_code=estado)

    @app.middleware("http")
    async def limitar_y_registrar(peticion: Request, seguir):
        inicio = time.perf_counter()
        largo = peticion.headers.get("content-length", "")
        if peticion.method == "POST" and (not largo.isdigit() or int(largo) > MAX_BYTES + 10_000):
            respuesta = falla(413, "pesada", error("pesada", idioma_de(peticion)))  # sin leer el archivo
        else:
            respuesta = await seguir(peticion)
        # Se registra la ruta, no la búsqueda ni quién la hizo.
        registro.info("%s %s %s %.0f ms", peticion.method, peticion.url.path, respuesta.status_code,
                      1000 * (time.perf_counter() - inicio))
        return respuesta

    @app.exception_handler(ImagenInvalida)
    async def foto_mala(peticion, e):
        return falla(413 if e.codigo in ("pesada", "enorme") else 422, e.codigo, error(e.codigo, idioma_de(peticion)))

    @app.exception_handler(NoExiste)
    async def no_existe(peticion, e):
        return falla(404, "no_existe", f"No existe: {e.args[0]}")

    @app.get("/v1/salud")
    def salud():
        return {"estado": "ok", "version": app.state.pebre.motor.version}

    @app.get("/v1/informacion")
    def informacion():
        return app.state.pebre.informacion()

    @app.get("/v1/carta")
    def carta(idioma: Idioma = "es"):
        return app.state.pebre.carta(idioma)

    @app.get("/v1/ingredientes")
    def ingredientes(idioma: Idioma = "es"):
        return app.state.pebre.ingredientes(idioma)

    @app.get("/v1/platos/{plato}")
    def plato(plato: str, idioma: Idioma = "es"):
        return app.state.pebre.plato(plato, idioma)

    @app.get("/v1/buscar")
    def buscar(q: Annotated[str, Query(max_length=80)] = "", evitar: Annotated[list[str], Query()] = [], idioma: Idioma = "es"):
        return app.state.pebre.buscar(q, evitar, idioma)

    @app.post("/v1/identificar")
    def identificar(foto: Annotated[UploadFile, File(description="JPG, PNG, WEBP, HEIC…, hasta 15 MB")], idioma: Idioma = "es"):
        contenido = foto.file.read(MAX_BYTES + 1)
        with turno:  # cada foto ocupa memoria y procesador: las demás esperan
            return app.state.pebre.identificar(contenido, idioma)

    @app.post("/v1/opiniones", status_code=201)
    def opinar(opinion: Opinion):
        app.state.pebre.opinar(opinion.estado, opinion.sugerido, opinion.correcto)
        return {"guardada": True}

    return app


app = crear()
