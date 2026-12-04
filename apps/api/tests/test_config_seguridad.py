"""Configuración de seguridad: secreto JWT en producción y arranque de la API."""

from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from bomberos_api.config import SECRETOS_JWT_INSEGUROS, Settings
from bomberos_api.core import admin_inicial
from bomberos_api.core.admin_inicial import ConfiguracionArranqueError

SECRETO_PROPIO = "Zr8f2Qm4Lw9xVt7Kp3Hs6Nd1Bc5Jy0Ge-propio-de-esta-instalacion"


@pytest.mark.parametrize("secreto", sorted(SECRETOS_JWT_INSEGUROS))
@pytest.mark.parametrize("entorno", ["production", "prod", "PRODUCTION"])
def test_produccion_no_arranca_con_secreto_por_defecto(secreto: str, entorno: str) -> None:
    with pytest.raises(ValidationError) as exc:
        Settings(app_env=entorno, jwt_secret_key=secreto)
    assert "JWT_SECRET_KEY" in str(exc.value)


def test_el_valor_por_defecto_del_codigo_esta_en_la_lista_negra() -> None:
    assert Settings.model_fields["jwt_secret_key"].default in SECRETOS_JWT_INSEGUROS


def test_produccion_arranca_con_secreto_propio() -> None:
    s = Settings(app_env="production", jwt_secret_key=SECRETO_PROPIO)
    assert s.is_production and s.jwt_secret_key == SECRETO_PROPIO


def test_desarrollo_admite_el_secreto_por_defecto() -> None:
    s = Settings(app_env="development", jwt_secret_key="dev-secret-change-me")
    assert not s.is_production


def test_clave_de_arranque_no_se_muestra() -> None:
    s = Settings(bootstrap_admin_password="Clave#Secreta2027")
    assert isinstance(s.bootstrap_admin_password, SecretStr)
    assert "Clave#Secreta2027" not in repr(s)


async def test_arranque_tolera_bd_inaccesible(monkeypatch) -> None:
    @asynccontextmanager
    async def sin_bd():
        raise ConnectionRefusedError("BD no disponible")
        yield  # pragma: no cover

    monkeypatch.setattr(admin_inicial, "session_scope", sin_bd)
    await admin_inicial.preparar_administrador_inicial()  # no lanza


async def test_arranque_se_detiene_si_falta_configuracion(monkeypatch) -> None:
    @asynccontextmanager
    async def sesion_falsa():
        yield object()

    async def falla(_session, _settings):
        raise ConfiguracionArranqueError("falta BOOTSTRAP_ADMIN_PASSWORD")

    monkeypatch.setattr(admin_inicial, "session_scope", sesion_falsa)
    monkeypatch.setattr(admin_inicial, "asegurar_administrador_inicial", falla)
    with pytest.raises(ConfiguracionArranqueError):
        await admin_inicial.preparar_administrador_inicial()


def test_los_scripts_sql_no_crean_cuentas_con_clave_fija() -> None:
    """sql/04_seed.sql ya no inserta usuarios: ninguna contraseña en el repositorio."""
    sql = Path(__file__).resolve().parents[3] / "sql"
    scripts = sorted(sql.glob("*.sql"))
    assert scripts, f"no se encontraron scripts en {sql}"
    for script in scripts:
        contenido = script.read_text(encoding="utf-8").lower()
        assert "insert into seguridad.usuarios" not in contenido, script.name
        assert "crypt(" not in contenido, script.name
