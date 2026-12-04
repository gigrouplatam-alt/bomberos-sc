"""Política de contraseñas vigente (RF-02, RNF-01).

Una sola definición para el cambio de contraseña del usuario y para la
contraseña del administrador inicial que se crea al arrancar la API.
"""

import re

LONGITUD_MINIMA = 10
LONGITUD_MAXIMA = 128


def validar_politica_password(clave: str) -> str:
    """Devuelve la clave si cumple la política; si no, lanza ValueError con el
    motivo en español (Pydantic lo convierte en un 422 legible)."""
    if len(clave) < LONGITUD_MINIMA:
        raise ValueError(
            f"La contraseña debe tener al menos {LONGITUD_MINIMA} caracteres."
        )
    if len(clave) > LONGITUD_MAXIMA:
        raise ValueError(
            f"La contraseña no puede superar {LONGITUD_MAXIMA} caracteres."
        )
    if not re.search(r"[A-Z]", clave):
        raise ValueError("La contraseña debe incluir al menos una mayúscula.")
    if not re.search(r"[a-z]", clave):
        raise ValueError("La contraseña debe incluir al menos una minúscula.")
    if not re.search(r"\d", clave):
        raise ValueError("La contraseña debe incluir al menos un dígito.")
    if not re.search(r"[^A-Za-z0-9]", clave):
        raise ValueError("La contraseña debe incluir al menos un carácter especial.")
    return clave
