"""Panel de estado de los tres servicios: http://127.0.0.1:8000"""
import ast
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

RAIZ = Path(__file__).resolve().parents[1]
WEB = Path(__file__).parent / "web"
SERVICIOS = ["catalogo", "carrito", "ordenes"]

app = FastAPI(title="EasyShop - Infraestructura")


def verificar(servicio):
    """Ejecuta salud.py del servicio y devuelve su resultado."""
    try:
        proceso = subprocess.run(
            [sys.executable, RAIZ / "servicios" / servicio / "salud.py"],
            capture_output=True, text=True, timeout=20,
        )
        return ast.literal_eval(proceso.stdout.strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, IndexError, ValueError, SyntaxError):
        return {"servicio": servicio, "estado": "no disponible"}


@app.get("/estado")
def estado():
    with ThreadPoolExecutor() as hilos:
        return list(hilos.map(verificar, SERVICIOS))


@app.get("/", include_in_schema=False)
def interfaz():
    return FileResponse(WEB / "index.html")


app.mount("/web", StaticFiles(directory=WEB), name="web")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
