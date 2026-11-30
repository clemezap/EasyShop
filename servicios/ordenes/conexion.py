"""Conexión del servicio de órdenes a PostgreSQL."""
import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

from errores import DatosInvalidos, ServicioNoDisponible

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def variable(nombre):
    valor = os.getenv(nombre)
    if not valor:
        raise SystemExit(f"Falta {nombre} en el archivo .env")
    return valor


@contextmanager
def transaccion():
    """Abre una transacción: COMMIT si todo sale bien, ROLLBACK si hay un error."""
    try:
        with psycopg.connect(
            host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
            port=5432,
            dbname="easyshop",
            user=variable("POSTGRES_USER"),
            password=variable("POSTGRES_PASSWORD"),
            row_factory=dict_row,
            # Los tiempos límite evitan que el servicio se quede colgado.
            connect_timeout=3,
            options="-c statement_timeout=5000",
        ) as conexion:
            yield conexion
    except (psycopg.DataError, psycopg.IntegrityError) as e:
        raise DatosInvalidos(f"PostgreSQL rechazó los datos: {e.diag.message_primary}") from e
    except psycopg.Error as e:
        raise ServicioNoDisponible("PostgreSQL no está disponible") from e


def preparar():
    """Crea las tablas. Se puede ejecutar varias veces."""
    sql = (Path(__file__).parent / "esquema.sql").read_text(encoding="utf-8")
    with transaccion() as con:
        con.execute(sql)
