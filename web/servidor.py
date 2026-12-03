"""Servidor web de EasyShop para desarrollo: http://127.0.0.1:8080

Hace lo mismo que hará Nginx en la EC2:
  /            tienda (página del cliente)
  /admin/      página del administrador
  /catalogo/*  -> servicio de catálogo  (8001)
  /carrito/*   -> servicio de carrito   (8002)
  /ordenes/*   -> servicio de órdenes   (8003)

Las páginas solo hablan con este servidor, así que no hace falta CORS.
"""
import os
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

PUBLICO = Path(__file__).parent / "publico"
SERVICIOS = {
    "catalogo": ("catálogo", os.getenv("CATALOGO_URL", "http://127.0.0.1:8001")),
    "carrito": ("carrito", os.getenv("CARRITO_URL", "http://127.0.0.1:8002")),
    "ordenes": ("órdenes", os.getenv("ORDENES_URL", "http://127.0.0.1:8003")),
}
# Encabezados que se reenvían en cada sentido
PETICION = {"accept", "authorization", "content-type"}
RESPUESTA = {"content-type", "cache-control", "etag", "last-modified"}


@asynccontextmanager
async def al_iniciar(app):
    # Tiempo límite: si un servicio se cuelga, la página recibe un 504 controlado.
    async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=2.0)) as cliente:
        app.state.http = cliente
        yield


app = FastAPI(title="EasyShop - Servidor web", lifespan=al_iniciar, docs_url=None, redoc_url=None)


async def reenviar(servicio, ruta, peticion: Request):
    nombre, base = SERVICIOS[servicio]
    try:
        respuesta = await peticion.app.state.http.request(
            peticion.method,
            f"{base.rstrip('/')}/{ruta}",
            params=peticion.query_params,
            content=await peticion.body(),
            headers={k: v for k, v in peticion.headers.items() if k.lower() in PETICION},
        )
    except httpx.TimeoutException:
        return JSONResponse({"detail": f"El servicio de {nombre} tardó demasiado en responder"}, 504)
    except httpx.HTTPError:
        return JSONResponse({"detail": f"El servicio de {nombre} no está disponible"}, 503)
    return Response(
        respuesta.content,
        respuesta.status_code,
        headers={k: v for k, v in respuesta.headers.items() if k.lower() in RESPUESTA},
    )


METODOS = ["GET", "POST", "PUT", "DELETE"]
for _servicio in SERVICIOS:
    async def ruta_servicio(ruta: str, request: Request, _s=_servicio):
        return await reenviar(_s, ruta, request)

    app.add_api_route(f"/{_servicio}/{{ruta:path}}", ruta_servicio, methods=METODOS,
                      include_in_schema=False)

# Al final, para que no tape las rutas de los servicios.
app.mount("/", StaticFiles(directory=PUBLICO, html=True), name="publico")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("WEB_PORT", "8080")))
