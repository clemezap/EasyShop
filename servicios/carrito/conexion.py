"""Conexión del servicio de carrito a Redis."""
import os
from pathlib import Path

from dotenv import load_dotenv
from redis import ConnectionError as RedisConnectionError
from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def variable(nombre):
    valor = os.getenv(nombre)
    if not valor:
        raise SystemExit(f"Falta {nombre} en el archivo .env")
    return valor


# Los tiempos límite evitan que el servicio se quede colgado si Redis falla.
redis = Redis(
    host=os.getenv("REDIS_HOST", "127.0.0.1"),
    port=6379,
    password=variable("REDIS_PASSWORD"),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
    retry=Retry(NoBackoff(), 1, supported_errors=(RedisConnectionError,)),
)

# Direcciones de los otros servicios: el carrito se comunica con ellos por su API.
CATALOGO_URL = os.getenv("CATALOGO_URL", "http://127.0.0.1:8001").rstrip("/")
ORDENES_URL = os.getenv("ORDENES_URL", "http://127.0.0.1:8003").rstrip("/")
# Token que piden catálogo y órdenes para las operaciones internas (crear la orden, validar la contraseña).
TOKEN_SERVICIOS = os.getenv("TOKEN_SERVICIOS", "")
