from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from bomberos_api.core.politica_password import validar_politica_password


class LoginRequest(BaseModel):
    """Login: usar /auth/login con OAuth2 form (username + password)."""

    usuario: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # segundos
    # RF-02: si es True, el cliente debe llevar al usuario a cambiar la
    # contraseña; la API rechaza todo lo demás con 403 hasta que lo haga.
    debe_cambiar_password: bool = False


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    password_actual: str = Field(min_length=1, max_length=128)
    password_nuevo: str

    @field_validator("password_nuevo")
    @classmethod
    def password_strength(cls, v: str) -> str:
        return validar_politica_password(v)


class UsuarioMeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    usuario: str
    nombre_completo: str
    correo: EmailStr | None
    activo: bool
    bloqueado: bool
    debe_cambiar_password: bool
    mfa_activo: bool
    funcionario_id: int | None
    roles: list[str] = []
