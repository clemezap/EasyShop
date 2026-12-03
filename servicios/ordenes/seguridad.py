"""Token para las operaciones que solo pueden hacer otros servicios o el administrador.

El token viaja en el encabezado "X-Token-Servicio" y se define en TOKEN_SERVICIOS.
En las EC2 es obligatorio (docker-compose.yml no arranca sin él); si no está
definido (desarrollo local) no se exige.
"""
import hmac
import os
from typing import Annotated

from fastapi import Depends
from fastapi.security import APIKeyHeader

import conexion  # noqa: F401  (carga el .env antes de leer TOKEN_SERVICIOS)
from errores import AccesoDenegado

TOKEN = os.getenv("TOKEN_SERVICIOS", "")

encabezado = APIKeyHeader(
    name="X-Token-Servicio", auto_error=False,
    description="Token compartido entre servicios (TOKEN_SERVICIOS)")


def requiere_token(valor: Annotated[str | None, Depends(encabezado)]):
    if not TOKEN:
        return
    # compare_digest tarda lo mismo aunque los textos difieran al inicio.
    if not valor or not hmac.compare_digest(valor.encode(), TOKEN.encode()):
        raise AccesoDenegado("Operación reservada para otros servicios o el administrador")
