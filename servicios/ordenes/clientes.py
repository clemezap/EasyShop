"""Clientes de la tienda y sus cuentas."""
import contrasenas
from conexion import transaccion
from errores import ClienteNoEncontrado, CorreoRegistrado, CredencialesInvalidas

# Nunca se devuelve password_hash.
COLUMNAS = "id, nombre, email, creado_en"


def registrar(nombre, email, password=None):
    """Registra un cliente. Sin contraseña no puede iniciar sesión en la tienda."""
    email = email.strip().lower()
    password_hash = contrasenas.generar_hash(password) if password else None
    with transaccion() as con:
        # La restricción UNIQUE también lo impide; esto solo da un mensaje claro.
        if con.execute("SELECT 1 FROM clientes WHERE email = %s", (email,)).fetchone():
            raise CorreoRegistrado("Ya existe una cuenta con ese correo")
        fila = con.execute(
            """INSERT INTO clientes (nombre, email, password_hash)
               VALUES (%s, %s, %s) RETURNING id""",
            (nombre.strip(), email, password_hash),
        ).fetchone()
    return fila["id"]


def autenticar(email, password):
    """Devuelve el cliente si el correo y la contraseña coinciden."""
    with transaccion() as con:
        fila = con.execute(
            f"SELECT {COLUMNAS}, password_hash FROM clientes WHERE email = %s",
            (email.strip().lower(),),
        ).fetchone()
    if fila is None or not contrasenas.verificar(password, fila.pop("password_hash")):
        raise CredencialesInvalidas("Correo o contraseña incorrectos")
    return fila


def obtener(cliente_id):
    with transaccion() as con:
        fila = con.execute(
            f"SELECT {COLUMNAS} FROM clientes WHERE id = %s", (cliente_id,)).fetchone()
    if fila is None:
        raise ClienteNoEncontrado(f"No existe el cliente {cliente_id}")
    return fila


def listar():
    """Clientes con su número de órdenes y lo que han gastado."""
    with transaccion() as con:
        return con.execute(
            """SELECT c.id, c.nombre, c.email, c.creado_en,
                      COUNT(o.id) AS num_ordenes,
                      COALESCE(SUM(o.total), 0) AS total_gastado,
                      MAX(o.creada_en) AS ultima_compra
               FROM clientes c LEFT JOIN ordenes o ON o.cliente_id = c.id
               GROUP BY c.id
               ORDER BY ultima_compra DESC NULLS LAST, c.id DESC"""
        ).fetchall()
