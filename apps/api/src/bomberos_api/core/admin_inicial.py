"""Cuenta de administración inicial, creada por la API al arrancar.

El repositorio es público: ninguna contraseña de administración puede vivir en
los scripts SQL. Al arrancar, la API comprueba si existe algún usuario con rol
ADMIN:

- Si existe (cualquier instalación ya en uso), no hace nada: no crea cuentas
  ni toca contraseñas, aunque BOOTSTRAP_ADMIN_PASSWORD esté definida.
- Si no existe, crea BOOTSTRAP_ADMIN_USER con la contraseña de
  BOOTSTRAP_ADMIN_PASSWORD (validada con la política vigente), el rol ADMIN y
  `debe_cambiar_password = TRUE`, de modo que la API exige cambiarla en el
  primer inicio de sesión (RF-02).
- Si no existe y la variable no está definida, la API NO arranca y explica
  qué falta.

Un bloqueo consultivo de transacción evita que dos workers de uvicorn que
arrancan a la vez creen la cuenta dos veces.
"""

from sqlalchemy import text
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from bomberos_api.config import Settings, get_settings
from bomberos_api.core.politica_password import validar_politica_password
from bomberos_api.core.security import hash_password
from bomberos_api.database import session_scope
from bomberos_api.logging import get_logger

# Clave arbitraria y fija del bloqueo consultivo (pg_advisory_xact_lock).
_CLAVE_BLOQUEO = 7_402_026_001


class ConfiguracionArranqueError(RuntimeError):
    """Configuración insuficiente para arrancar: la API debe detenerse."""


async def asegurar_administrador_inicial(session: AsyncSession, settings: Settings) -> str:
    """Garantiza que exista al menos un administrador.

    Devuelve "existente" si ya había uno o "creado" si lo creó. No confirma la
    transacción: lo hace quien llama.
    """
    esquema = await session.scalar(
        text(
            "SELECT to_regclass('seguridad.usuarios') IS NOT NULL "
            "AND to_regclass('seguridad.usuario_roles') IS NOT NULL "
            "AND to_regclass('seguridad.roles') IS NOT NULL"
        )
    )
    if not esquema:
        raise ConfiguracionArranqueError(
            "El esquema de la base de datos no está cargado (faltan las tablas de "
            "seguridad). Ejecute sql/99_run_all.sql antes de arrancar la API."
        )

    await session.execute(
        text("SELECT pg_advisory_xact_lock(:k)").bindparams(k=_CLAVE_BLOQUEO)
    )
    hay_admin = await session.scalar(
        text(
            "SELECT EXISTS (SELECT 1 FROM seguridad.usuario_roles ur "
            "JOIN seguridad.roles r ON r.id = ur.rol_id WHERE r.codigo = 'ADMIN')"
        )
    )
    if hay_admin:
        return "existente"

    clave = (
        settings.bootstrap_admin_password.get_secret_value()
        if settings.bootstrap_admin_password is not None
        else ""
    )
    if not clave:
        raise ConfiguracionArranqueError(
            "No existe ningún usuario con rol ADMIN y BOOTSTRAP_ADMIN_PASSWORD no está "
            "definida. Defina BOOTSTRAP_ADMIN_PASSWORD (y, si lo desea, "
            "BOOTSTRAP_ADMIN_USER y BOOTSTRAP_ADMIN_EMAIL) para que la API cree la "
            "cuenta de administración inicial; se exigirá cambiar esa contraseña en "
            "el primer inicio de sesión."
        )
    try:
        validar_politica_password(clave)
    except ValueError as e:
        raise ConfiguracionArranqueError(
            f"BOOTSTRAP_ADMIN_PASSWORD no cumple la política de contraseñas: {e}"
        ) from None

    usuario = settings.bootstrap_admin_user.strip()
    if not usuario:
        raise ConfiguracionArranqueError("BOOTSTRAP_ADMIN_USER no puede estar vacío.")

    rol_admin = await session.scalar(
        text("SELECT id FROM seguridad.roles WHERE codigo = 'ADMIN'")
    )
    if rol_admin is None:
        raise ConfiguracionArranqueError(
            "No existe el rol ADMIN en seguridad.roles. Ejecute sql/99_run_all.sql."
        )
    if await session.scalar(
        text("SELECT id FROM seguridad.usuarios WHERE usuario = :u").bindparams(u=usuario)
    ):
        raise ConfiguracionArranqueError(
            f"Ya existe el usuario '{usuario}' y no tiene el rol ADMIN. Elija otro "
            "BOOTSTRAP_ADMIN_USER o asigne el rol ADMIN a esa cuenta manualmente; la "
            "API no modifica cuentas existentes."
        )

    correo = (settings.bootstrap_admin_email or "").strip() or None
    usuario_id = await session.scalar(
        text(
            "INSERT INTO seguridad.usuarios "
            "(usuario, password_hash, nombre_completo, correo, activo, debe_cambiar_password) "
            "VALUES (:u, :h, 'Administrador inicial', :c, TRUE, TRUE) RETURNING id"
        ).bindparams(u=usuario, h=hash_password(clave), c=correo)
    )
    await session.execute(
        text(
            "INSERT INTO seguridad.usuario_roles (usuario_id, rol_id) VALUES (:u, :r)"
        ).bindparams(u=usuario_id, r=rol_admin)
    )
    return "creado"


async def preparar_administrador_inicial() -> None:
    """Paso del arranque de la API (lifespan).

    Los errores de configuración detienen el arranque. Si la base de datos no
    responde, se registra una advertencia y la API arranca igual (como antes):
    sin base de datos no puede atender peticiones autenticadas, y la
    comprobación se repite en el siguiente arranque.
    """
    log = get_logger("arranque")
    settings = get_settings()
    try:
        async with session_scope() as session:
            resultado = await asegurar_administrador_inicial(session, settings)
    except ConfiguracionArranqueError as e:
        log.error("arranque_detenido", motivo=str(e))
        raise
    except (OSError, TimeoutError, OperationalError, InterfaceError) as e:
        log.warning(
            "arranque_sin_bd",
            detalle="no se pudo comprobar la cuenta de administración inicial",
            error=f"{type(e).__name__}: {str(e)[:200]}",
        )
        return
    if resultado == "creado":
        log.warning(
            "administrador_inicial_creado",
            usuario=settings.bootstrap_admin_user,
            detalle="debe cambiar la contraseña en el primer inicio de sesión",
        )
    else:
        log.info("administrador_existente")
