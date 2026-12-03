"""API e interfaz web del servicio de carrito: http://127.0.0.1:8002"""
from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import Depends, FastAPI, Path as Ruta, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import carrito
import compra
import integracion
import salud
import sesiones
from errores import (
    CompraEnProceso, CredencialesInvalidas, DatosInvalidos, ProductoNoEncontrado,
    ProductoNoEstaEnCarrito, ServicioNoDisponible, SesionNoValida, SinExistencias,
)

WEB = Path(__file__).parent / "web"
PATRON_PRODUCTO = r"^[A-Za-z0-9_-]+$"
ProductoId = Annotated[str, Ruta(min_length=1, max_length=24, pattern=PATRON_PRODUCTO)]

app = FastAPI(title="EasyShop - Carrito")


# --- Errores controlados ---

def responder_error(codigo):
    return lambda _peticion, error: JSONResponse({"detail": str(error)}, codigo)


app.add_exception_handler(DatosInvalidos, responder_error(400))
app.add_exception_handler(CredencialesInvalidas, responder_error(401))
app.add_exception_handler(SesionNoValida, responder_error(401))
app.add_exception_handler(ProductoNoEncontrado, responder_error(404))
app.add_exception_handler(ProductoNoEstaEnCarrito, responder_error(404))
app.add_exception_handler(SinExistencias, responder_error(409))
app.add_exception_handler(CompraEnProceso, responder_error(409))
app.add_exception_handler(ServicioNoDisponible, responder_error(503))


@app.exception_handler(RequestValidationError)
def peticion_invalida(_: Request, error: RequestValidationError):
    campos = ", ".join(str(e["loc"][-1]) for e in error.errors())
    return JSONResponse({"detail": f"Valor no válido en: {campos}"}, 422)


# --- Estado ---

@app.get("/health")
def health():
    estado = salud.estado()
    return JSONResponse(estado, 503 if estado["estado"] == "no disponible" else 200)


# --- Sesiones ---

# El token viaja en el encabezado "Authorization: Bearer <token>".
portador = HTTPBearer(auto_error=False, description="Token que devuelve POST /sesiones")


def sesion_actual(
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(portador)],
):
    if credenciales is None:
        raise SesionNoValida("Inicia sesión para continuar")
    token = credenciales.credentials
    return {**sesiones.obtener(token), "token": token}


Sesion = Annotated[dict, Depends(sesion_actual)]


class Credenciales(BaseModel):
    email: str = Field(max_length=150)
    password: str = Field(max_length=100)


@app.post("/sesiones", status_code=201)
def iniciar_sesion(c: Credenciales):
    """Valida el correo y la contraseña con el servicio de órdenes y crea la sesión."""
    token, cliente = sesiones.iniciar(c.email, c.password)
    return {"token": token, "cliente_id": cliente["id"], "nombre": cliente["nombre"],
            "ttl": sesiones.TTL_SESION}


@app.get("/sesiones/actual")
def consultar_sesion(sesion: Sesion):
    token = sesion.pop("token")
    return {**sesion, "ttl": sesiones.tiempo_restante(token)}


@app.delete("/sesiones/actual", status_code=204)
def cerrar_sesion(sesion: Sesion):
    sesiones.cerrar(sesion["token"])


# --- Carrito del cliente con sesión ---

class Articulo(BaseModel):
    producto_id: str = Field(min_length=1, max_length=24, pattern=PATRON_PRODUCTO)
    cantidad: int = Field(default=1, le=1_000_000)


class Cantidad(BaseModel):
    cantidad: int = Field(le=1_000_000)


@app.get("/carrito")
def ver_carrito(sesion: Sesion):
    return compra.detallar(sesion["cliente_id"])


@app.post("/carrito", status_code=201)
def agregar_articulo(sesion: Sesion, articulo: Articulo):
    carrito.validar_cantidad(articulo.cantidad)
    # Solo se agregan productos que existen en el catálogo.
    if integracion.producto(articulo.producto_id) is None:
        raise ProductoNoEncontrado("El producto no existe en el catálogo")
    carrito.agregar(sesion["cliente_id"], articulo.producto_id, articulo.cantidad)
    return compra.detallar(sesion["cliente_id"])


@app.put("/carrito/{producto_id}")
def modificar_articulo(sesion: Sesion, producto_id: ProductoId, nueva: Cantidad):
    carrito.modificar(sesion["cliente_id"], producto_id, nueva.cantidad)
    return compra.detallar(sesion["cliente_id"])


@app.delete("/carrito/{producto_id}")
def eliminar_articulo(sesion: Sesion, producto_id: ProductoId):
    carrito.eliminar(sesion["cliente_id"], producto_id)
    return compra.detallar(sesion["cliente_id"])


@app.delete("/carrito")
def vaciar_carrito(sesion: Sesion):
    carrito.vaciar(sesion["cliente_id"])
    return compra.detallar(sesion["cliente_id"])


@app.post("/carrito/confirmar", status_code=201)
def confirmar_compra(sesion: Sesion):
    """Crea la orden con los precios del catálogo, descuenta el inventario y vacía el carrito."""
    return compra.confirmar(sesion["cliente_id"])


# --- Interfaz ---

@app.get("/", include_in_schema=False)
def interfaz():
    return FileResponse(WEB / "index.html")


app.mount("/web", StaticFiles(directory=WEB), name="web")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8002)
