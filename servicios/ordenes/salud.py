"""Verificación de estado del servicio de órdenes."""
import sys

from conexion import transaccion
from errores import ServicioNoDisponible


def estado():
    try:
        with transaccion() as con:
            con.execute("SELECT 1")
        postgres_ok = True
    except ServicioNoDisponible:
        postgres_ok = False
    return {
        "servicio": "ordenes",
        "estado": "ok" if postgres_ok else "no disponible",
        "postgresql": postgres_ok,
    }


if __name__ == "__main__":
    resultado = estado()
    print(resultado)
    sys.exit(0 if resultado["estado"] == "ok" else 1)
