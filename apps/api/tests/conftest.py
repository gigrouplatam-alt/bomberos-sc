"""Configuración común de todas las pruebas.

Al arrancar (lifespan), la API crea la cuenta de administración inicial si la
BD no tiene ninguna y se niega a arrancar si, en ese caso, falta
BOOTSTRAP_ADMIN_PASSWORD. Para que las pruebas que levantan la app con
TestClient funcionen también contra una BD de pruebas recién cargada, se fija
aquí una cuenta de arranque propia con clave aleatoria. Se hace antes de que
cualquier módulo llame a get_settings() (que guarda la configuración en caché).
"""

import os
import secrets

os.environ.setdefault("BOOTSTRAP_ADMIN_USER", "it_bootstrap_admin")
os.environ.setdefault("BOOTSTRAP_ADMIN_PASSWORD", f"Bt#{secrets.token_urlsafe(18)}7q")
