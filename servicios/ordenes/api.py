"""API e interfaz web del servicio de órdenes: http://127.0.0.1:8003"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import Depends, FastAPI, Path as Ruta, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import clientes
import conexion
import inventario
import ordenes
import salud
from errores import (
    AccesoDenegado, ClienteNoEncontrado, CorreoRegistrado, CredencialesInvalidas, DatosInvalidos,
    ProductoNoEncontrado, ServicioNoDisponible, SinExistencias,
)
from seguridad import requiere_token

WEB = Path(__file__).parent / "web"
ClienteId = Annotated[int, Ruta(ge=1, le=2**31 - 1)]
# Operaciones que solo hacen otros servicios (carrito) o el administrador.
SoloServicios = [Depends(requiere_token)]


@asynccontextmanager
async def al_iniciar(_):
    try:
        conexion.preparar()
    except ServicioNoDisponible as e:
        logging.warning("No se prepararon las tablas: %s. Reinicia el servicio.", e)
    yield


app = FastAPI(title="EasyShop - Órdenes", lifespan=al_iniciar)


# --- Errores controlados ---

def responder_error(codigo):
    return lambda _peticion, error: JSONResponse({"detail": str(error)}, codigo)


app.add_exception_handler(DatosInvalidos, responder_error(400))
app.add_exception_handler(CredencialesInvalidas, responder_error(401))
app.add_exception_handler(AccesoDenegado, responder_error(403))
app.add_exception_handler(ClienteNoEncontrado, responder_error(404))
app.add_exception_handler(CorreoRegistrado, responder_error(409))
app.add_exception_handler(ProductoNoEncontrado, responder_error(404))
app.add_exception_handler(SinExistencias, responder_error(409))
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


# --- Clientes ---

Email = Annotated[str, Field(max_length=150, pattern=r"^[^@\s]+@[^@\s]+$")]


class Cliente(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    email: Email
    password: str = Field(min_length=6, max_length=100)


class Credenciales(BaseModel):
    email: Email
    password: str = Field(max_length=100)


@app.post("/clientes", status_code=201)
def registrar_cliente(c: Cliente):
    return {"id": clientes.registrar(c.nombre, c.email, c.password)}


@app.post("/clientes/autenticar", dependencies=SoloServicios)
def autenticar_cliente(c: Credenciales):
    # Lo usa el servicio de carrito para crear la sesión al iniciar sesión.
    return clientes.autenticar(c.email, c.password)


@app.get("/clientes")
def listar_clientes():
    return clientes.listar()


@app.get("/clientes/{cliente_id}")
def consultar_cliente(cliente_id: ClienteId):
    return clientes.obtener(cliente_id)


# --- Inventario ---

class Existencias(BaseModel):
    stock: int


@app.get("/inventario")
def listar_inventario(ids: Annotated[str | None, Query(description="ids separados por comas")] = None):
    seleccion = None if ids is None else [i for i in ids.split(",") if i]
    return {"existencias": inventario.listar(seleccion)}


@app.get("/inventario/{producto_id}")
def consultar_inventario(producto_id: str):
    return {"producto_id": producto_id, "stock": inventario.consultar(producto_id)}


@app.put("/inventario/{producto_id}", dependencies=SoloServicios)
def establecer_inventario(producto_id: str, e: Existencias):
    # Un stock negativo lo rechaza PostgreSQL con CHECK.
    inventario.establecer(producto_id, e.stock)
    return {"producto_id": producto_id, "stock": e.stock}


# --- Órdenes ---

class Articulo(BaseModel):
    producto_id: str = Field(min_length=1, max_length=24)
    nombre: str | None = Field(default=None, max_length=200)
    cantidad: int
    precio_unitario: float


class Compra(BaseModel):
    cliente_id: int
    articulos: list[Articulo]


@app.post("/ordenes", status_code=201, dependencies=SoloServicios)
def confirmar_compra(compra: Compra):
    return ordenes.confirmar_compra(
        compra.cliente_id, [a.model_dump() for a in compra.articulos])


@app.get("/ordenes/cliente/{cliente_id}")
def historial(cliente_id: ClienteId):
    return ordenes.historial(cliente_id)


# --- Interfaz ---

@app.get("/", include_in_schema=False)
def interfaz():
    return FileResponse(WEB / "index.html")


app.mount("/web", StaticFiles(directory=WEB), name="web")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8003)
