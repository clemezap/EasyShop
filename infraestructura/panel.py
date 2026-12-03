"""Panel de estado de los tres servicios: http://127.0.0.1:8000

Consulta el /health de cada servicio por HTTP (cada uno corre en su EC2).
Las direcciones salen de CATALOGO_URL, CARRITO_URL y ORDENES_URL del .env de la raíz.
"""
import asyncio
import os
from pathlib import Path

import httpx
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

WEB = Path(__file__).parent / "web"
SERVICIOS = {
    "catalogo": os.getenv("CATALOGO_URL", "http://127.0.0.1:8001"),
    "carrito": os.getenv("CARRITO_URL", "http://127.0.0.1:8002"),
    "ordenes": os.getenv("ORDENES_URL", "http://127.0.0.1:8003"),
}

app = FastAPI(title="EasyShop - Infraestructura")


async def verificar(cliente, servicio, url):
    try:
        respuesta = await cliente.get(f"{url.rstrip('/')}/health")
        return respuesta.json()
    except (httpx.HTTPError, ValueError):
        return {"servicio": servicio, "estado": "no disponible"}


@app.get("/estado")
async def estado():
    async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as cliente:
        return await asyncio.gather(*(verificar(cliente, s, u) for s, u in SERVICIOS.items()))


@app.get("/", include_in_schema=False)
def interfaz():
    return FileResponse(WEB / "index.html")


app.mount("/web", StaticFiles(directory=WEB), name="web")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
