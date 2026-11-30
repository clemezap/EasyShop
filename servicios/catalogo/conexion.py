"""Conexiones del servicio de catálogo: MongoDB (datos) y Redis (caché)."""
import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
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


# Los tiempos límite evitan que el servicio se quede colgado si una base falla.
mongo = MongoClient(
    host=os.getenv("MONGO_HOST", "127.0.0.1"),
    port=27017,
    username=variable("MONGO_USER"),
    password=variable("MONGO_PASSWORD"),
    authSource="admin",
    directConnection=True,
    serverSelectionTimeoutMS=3000,
    connectTimeoutMS=3000,
    socketTimeoutMS=5000,
)
db = mongo["easyshop"]

redis = Redis(
    host=os.getenv("REDIS_HOST", "127.0.0.1"),
    port=6379,
    password=variable("REDIS_PASSWORD"),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
    retry=Retry(NoBackoff(), 1, supported_errors=(RedisConnectionError,)),
)
