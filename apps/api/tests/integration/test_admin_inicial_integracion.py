"""Cuenta de administración inicial creada por la API al arrancar.

Cada prueba trabaja dentro de UNA transacción que se revierte al final: para
simular «no existe ningún administrador» se quitan las asignaciones del rol
ADMIN dentro de la transacción, sin afectar a la BD de pruebas compartida.
"""

import secrets
from collections.abc import AsyncIterator

import pytest
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bomberos_api.config import get_settings
from bomberos_api.core.admin_inicial import (
    ConfiguracionArranqueError,
    asegurar_administrador_inicial,
)
from bomberos_api.core.security import verify_password
from bomberos_api.database import dispose_engine, get_session_factory
from tests.integration.conftest import ADMIN_USER, _asegurar_admin_de_pruebas

CLAVE_INICIAL = "Inicial#Arranque2027"


@pytest.fixture
async def sesion(pg) -> AsyncIterator[AsyncSession]:
    await _asegurar_admin_de_pruebas(pg)
    async with get_session_factory()() as s:
        try:
            yield s
        finally:
            await s.rollback()
    await dispose_engine()


def _config(clave: str | None, usuario: str | None = None, correo: str | None = None):
    return get_settings().model_copy(
        update={
            "bootstrap_admin_user": usuario or f"it_ini_{secrets.token_hex(4)}",
            "bootstrap_admin_password": SecretStr(clave) if clave is not None else None,
            "bootstrap_admin_email": correo,
        }
    )


async def _sin_administradores(s: AsyncSession) -> None:
    await s.execute(
        text(
            "DELETE FROM seguridad.usuario_roles WHERE rol_id = "
            "(SELECT id FROM seguridad.roles WHERE codigo = 'ADMIN')"
        )
    )


async def _total_usuarios(s: AsyncSession) -> int:
    return await s.scalar(text("SELECT count(*) FROM seguridad.usuarios"))


@pytest.mark.parametrize("clave", [None, ""])
async def test_sin_administrador_y_sin_variable_no_arranca(sesion, clave):
    await _sin_administradores(sesion)
    antes = await _total_usuarios(sesion)
    with pytest.raises(ConfiguracionArranqueError) as exc:
        await asegurar_administrador_inicial(sesion, _config(clave))
    assert "BOOTSTRAP_ADMIN_PASSWORD" in str(exc.value)
    assert "ADMIN" in str(exc.value)
    assert await _total_usuarios(sesion) == antes


@pytest.mark.parametrize("debil", ["admin", "Admin2026", "sinmayuscula#2027", "SinEspecial2027"])
async def test_clave_inicial_debil_no_arranca(sesion, debil):
    await _sin_administradores(sesion)
    with pytest.raises(ConfiguracionArranqueError) as exc:
        await asegurar_administrador_inicial(sesion, _config(debil))
    assert "política" in str(exc.value)


async def test_sin_administrador_crea_la_cuenta_con_cambio_obligatorio(sesion):
    await _sin_administradores(sesion)
    usuario = f"it_ini_{secrets.token_hex(4)}"
    correo = f"{usuario}@bomberos.local"
    resultado = await asegurar_administrador_inicial(
        sesion, _config(CLAVE_INICIAL, usuario=usuario, correo=correo)
    )
    assert resultado == "creado"

    fila = (
        await sesion.execute(
            text(
                "SELECT u.password_hash, u.debe_cambiar_password, u.activo, u.bloqueado, "
                "u.correo::text AS correo, array_agg(r.codigo) AS roles "
                "FROM seguridad.usuarios u "
                "JOIN seguridad.usuario_roles ur ON ur.usuario_id = u.id "
                "JOIN seguridad.roles r ON r.id = ur.rol_id "
                "WHERE u.usuario = :u GROUP BY u.id"
            ).bindparams(u=usuario)
        )
    ).one()
    assert fila.roles == ["ADMIN"]
    assert fila.debe_cambiar_password is True
    assert fila.activo is True and fila.bloqueado is False
    assert fila.correo == correo
    assert verify_password(CLAVE_INICIAL, fila.password_hash)
    assert CLAVE_INICIAL not in fila.password_hash

    # Un segundo arranque (otro worker o un reinicio) ya no crea nada.
    antes = await _total_usuarios(sesion)
    assert await asegurar_administrador_inicial(sesion, _config(CLAVE_INICIAL)) == "existente"
    assert await _total_usuarios(sesion) == antes


async def test_no_modifica_una_cuenta_existente_sin_rol_admin(sesion, pg):
    await _sin_administradores(sesion)
    hash_antes = await sesion.scalar(
        text("SELECT password_hash FROM seguridad.usuarios WHERE usuario = :u").bindparams(
            u=ADMIN_USER
        )
    )
    with pytest.raises(ConfiguracionArranqueError) as exc:
        await asegurar_administrador_inicial(
            sesion, _config(CLAVE_INICIAL, usuario=ADMIN_USER)
        )
    assert ADMIN_USER in str(exc.value)
    assert await sesion.scalar(
        text("SELECT password_hash FROM seguridad.usuarios WHERE usuario = :u").bindparams(
            u=ADMIN_USER
        )
    ) == hash_antes


@pytest.mark.parametrize("clave", [None, CLAVE_INICIAL])
async def test_con_administrador_existente_no_toca_nada(sesion, clave):
    """Caso del ambiente desplegado: ya hay administrador. Con o sin la variable
    definida, el arranque no crea cuentas ni cambia contraseñas."""
    antes = (
        await sesion.execute(
            text(
                "SELECT count(*) AS n, string_agg(password_hash, ',' ORDER BY id) AS h "
                "FROM seguridad.usuarios"
            )
        )
    ).one()
    assert await asegurar_administrador_inicial(sesion, _config(clave)) == "existente"
    despues = (
        await sesion.execute(
            text(
                "SELECT count(*) AS n, string_agg(password_hash, ',' ORDER BY id) AS h "
                "FROM seguridad.usuarios"
            )
        )
    ).one()
    assert (despues.n, despues.h) == (antes.n, antes.h)

