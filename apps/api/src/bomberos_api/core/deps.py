from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bomberos_api.core.errors import CambioPasswordRequerido
from bomberos_api.core.security import decode_token
from bomberos_api.database import get_session
from bomberos_api.models.usuario import Usuario

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

DbSession = Annotated[AsyncSession, Depends(get_session)]


async def get_usuario_autenticado(
    db: DbSession,
    token: Annotated[str, Depends(oauth2_scheme)],
) -> Usuario:
    """Valida el token de acceso y devuelve la cuenta, activa y sin bloqueo.

    NO comprueba el cambio de contraseña pendiente: solo la usan los endpoints
    que deben seguir disponibles mientras ese cambio no se haya hecho (ver
    `UsuarioAutenticado`). El resto de la API usa `get_current_user`.
    """
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No autenticado",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(token, expected_type="access")
    except ValueError:
        raise credentials_exc from None

    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_exc

    user = await db.scalar(select(Usuario).where(Usuario.id == int(user_id)))
    if user is None or not user.activo or user.bloqueado:
        raise credentials_exc

    return user


async def get_current_user(
    user: Annotated[Usuario, Depends(get_usuario_autenticado)],
) -> Usuario:
    """Cuenta autenticada y habilitada para operar (RF-02).

    Mientras `seguridad.usuarios.debe_cambiar_password` esté activo (cuenta
    nueva, contraseña restablecida por un administrador o administrador
    inicial), toda petición autenticada se rechaza con 403 y el código
    CAMBIO_PASSWORD_REQUERIDO. El indicador se lee de la BD en cada petición,
    así que un token emitido antes de un restablecimiento también queda
    limitado de inmediato.
    """
    if user.debe_cambiar_password:
        raise CambioPasswordRequerido()
    return user


CurrentUser = Annotated[Usuario, Depends(get_current_user)]

# Solo para /auth/me, /auth/change-password y /auth/logout: deben responder
# aunque el cambio de contraseña esté pendiente. /auth/refresh no depende del
# access token y tampoco exige el cambio (el nuevo token sigue limitado).
UsuarioAutenticado = Annotated[Usuario, Depends(get_usuario_autenticado)]


def require_role(*roles: str):
    """Dependency factory: exige que el usuario tenga al menos uno de estos códigos de rol."""

    async def _check(user: CurrentUser, db: DbSession) -> Usuario:
        from bomberos_api.models.usuario import Rol, UsuarioRol

        result = await db.execute(
            select(Rol.codigo)
            .join(UsuarioRol, UsuarioRol.rol_id == Rol.id)
            .where(UsuarioRol.usuario_id == user.id)
        )
        codigos = {r for r in result.scalars().all()}
        if "ADMIN" in codigos:
            return user
        if not codigos.intersection(roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requiere uno de los roles: {', '.join(roles)}",
            )
        return user

    return _check
