"""API e interfaz web del servicio de carrito: http://127.0.0.1:8002"""
from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import FastAPI, Path as Ruta, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import carrito
import salud
import sesiones
from errores import (
    DatosInvalidos, ProductoNoEstaEnCarrito, ServicioNoDisponible, SesionNoValida,
)

WEB = Path(__file__).parent / "web"
ClienteId = Annotated[int, Ruta(ge=1, le=2**31 - 1)]

app = FastAPI(title="EasyShop - Carrito")


# --- Errores controlados ---

def responder_error(codigo):
    return lambda _peticion, error: JSONResponse({"detail": str(error)}, codigo)


app.add_exception_handler(DatosInvalidos, responder_error(400))
app.add_exception_handler(ProductoNoEstaEnCarrito, responder_error(404))
app.add_exception_handler(SesionNoValida, responder_error(404))
app.add_exception_handler(ServicioNoDisponible, responder_error(503))


@app.exception_handler(RequestValidationError)
def peticion_invalida(_: Request, error: RequestValidationError):
    campos = ", ".join(str(e["loc"][-1]) for e in error.errors())
    return JSONResponse({"detail": f"Valor no válido en: {campos}"}, 422)


# --- Estado ---

@app.get("/health")
def health():
    estado = salud.estado()
    return JSONResponse(estado, 200 if estado["estado"] == "ok" else 503)


# --- Carrito ---

class Articulo(BaseModel):
    producto_id: str = Field(min_length=1, max_length=24, pattern=r"^[A-Za-z0-9_-]+$")
    cantidad: int = Field(default=1, le=1_000_000)


class Cantidad(BaseModel):
    cantidad: int = Field(le=1_000_000)


@app.get("/carrito/{cliente_id}")
def ver_carrito(cliente_id: ClienteId):
    return {"articulos": carrito.obtener(cliente_id), "ttl": carrito.tiempo_restante(cliente_id)}


@app.post("/carrito/{cliente_id}", status_code=201)
def agregar_articulo(cliente_id: ClienteId, articulo: Articulo):
    carrito.agregar(cliente_id, articulo.producto_id, articulo.cantidad)
    return ver_carrito(cliente_id)


@app.put("/carrito/{cliente_id}/{producto_id}")
def modificar_articulo(cliente_id: ClienteId, producto_id: str, nueva: Cantidad):
    carrito.modificar(cliente_id, producto_id, nueva.cantidad)
    return ver_carrito(cliente_id)


@app.delete("/carrito/{cliente_id}/{producto_id}")
def eliminar_articulo(cliente_id: ClienteId, producto_id: str):
    carrito.eliminar(cliente_id, producto_id)
    return ver_carrito(cliente_id)


@app.delete("/carrito/{cliente_id}")
def vaciar_carrito(cliente_id: ClienteId):
    carrito.vaciar(cliente_id)
    return ver_carrito(cliente_id)


# --- Sesiones ---

class NuevaSesion(BaseModel):
    cliente_id: int = Field(ge=1, le=2**31 - 1)


@app.post("/sesiones", status_code=201)
def crear_sesion(nueva: NuevaSesion):
    return {"token": sesiones.crear(nueva.cliente_id)}


@app.get("/sesiones/{token}")
def consultar_sesion(token: str):
    return {**sesiones.obtener(token), "ttl": sesiones.tiempo_restante(token)}


@app.delete("/sesiones/{token}", status_code=204)
def cerrar_sesion(token: str):
    sesiones.cerrar(token)


# --- Interfaz ---

@app.get("/", include_in_schema=False)
def interfaz():
    return FileResponse(WEB / "index.html")


app.mount("/web", StaticFiles(directory=WEB), name="web")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8002)
