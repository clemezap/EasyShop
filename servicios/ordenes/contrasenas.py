"""Hash de contraseñas con PBKDF2-SHA256 (biblioteca estándar de Python)."""
import hashlib
import hmac
import secrets

ITERACIONES = 200_000


def generar_hash(password):
    """Devuelve 'pbkdf2_sha256$iteraciones$sal$hash' para guardar en la base."""
    sal = secrets.token_hex(16)
    resumen = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(sal), ITERACIONES)
    return f"pbkdf2_sha256${ITERACIONES}${sal}${resumen.hex()}"


def verificar(password, guardado):
    if not guardado:
        return False
    try:
        _, iteraciones, sal, esperado = guardado.split("$")
        resumen = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(sal), int(iteraciones))
    except ValueError:
        return False
    # compare_digest tarda lo mismo aunque los textos difieran al inicio.
    return hmac.compare_digest(resumen.hex(), esperado)
