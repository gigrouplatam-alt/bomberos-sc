from functools import lru_cache
from typing import Annotated

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Valor por defecto del código y marcadores de posición que circularon en
# .env.example y docker-compose.yml. Sirven para desarrollo y pruebas, pero en
# producción firmarían tokens con un secreto público: la API no arranca.
SECRETOS_JWT_INSEGUROS = frozenset(
    {
        "dev-secret-change-me",
        "cambiar-esto-en-produccion-debe-ser-largo-y-aleatorio",
    }
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    app_env: str = "development"
    app_name: str = "bomberos-api"
    app_debug: bool = False

    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/bomberos_caracas"
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_db_url(cls, v: str) -> str:
        # Railway/Render entregan postgresql:// — necesitamos +asyncpg para SQLAlchemy async
        if isinstance(v, str) and v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://") :]
        if isinstance(v, str) and v.startswith("postgresql://") and "+asyncpg" not in v:
            v = "postgresql+asyncpg://" + v[len("postgresql://") :]
        return v

    jwt_secret_key: str = Field(default="dev-secret-change-me", min_length=16)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7

    # NoDecode: pydantic-settings intentaba json.loads() sobre el env ANTES del
    # validador split_cors, y el formato "a,b" de docker-compose crasheaba el boot.
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://localhost:5173",
    ]
    rate_limit_per_minute: int = 120

    log_level: str = "INFO"
    log_format: str = "json"

    # Almacenamiento local (intranet sin acceso a internet).
    # Carpeta raíz donde se guardan fotos, huellas, firmas, documentos.
    storage_path: str = "./data/uploads"

    # Cuenta de administración inicial. Solo se usa si la BD no tiene ningún
    # usuario con rol ADMIN: la API la crea al arrancar con el cambio de
    # contraseña obligatorio activado. Si falta la contraseña en ese caso, la
    # API no arranca. Con un administrador existente se ignora por completo.
    bootstrap_admin_user: str = "admin"
    bootstrap_admin_password: SecretStr | None = None
    bootstrap_admin_email: str | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_cors(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}

    @model_validator(mode="after")
    def secreto_jwt_propio_en_produccion(self) -> "Settings":
        if self.is_production and self.jwt_secret_key in SECRETOS_JWT_INSEGUROS:
            raise ValueError(
                "JWT_SECRET_KEY usa un valor por defecto publicado en el repositorio; "
                "la API no arranca en producción (APP_ENV="
                f"{self.app_env}) con él. Defina JWT_SECRET_KEY con una cadena "
                "aleatoria propia, por ejemplo: "
                'python -c "import secrets; print(secrets.token_urlsafe(64))"'
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
