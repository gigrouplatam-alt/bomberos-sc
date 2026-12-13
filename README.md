# Sistema de información integral para la gestión de recursos humanos

Sistema web para la gestión del personal, con el Cuerpo de Bomberos del Distrito
Capital (CBDC) como caso de estudio. Sustituye a la aplicación anterior de la
sede central y a las hojas de cálculo del resto de las dependencias.

- **Base de datos:** PostgreSQL 16 — 148 tablas en 15 esquemas
- **API:** FastAPI 0.115 + SQLAlchemy 2 + asyncpg — 295 endpoints en 16 routers
- **Interfaz:** Next.js 14 + TypeScript — 60 páginas
- **Empaquetado:** Docker Compose, cuatro contenedores (PostgreSQL, API, interfaz y Caddy)

Ambiente de certificación, con datos ficticios: https://bomberos.gigrouplatam.com

## Estructura del repositorio

```
sql/                       Esquema de la base de datos (fuente de verdad)
  01_base.sql              Extensiones, esquemas, tipos, catálogos, geografía, organización, seguridad
  02_dominio.sql           Personal, salud, operaciones, carrera, dotación, beneficios, egresos
  03_funciones_vistas.sql  Funciones, disparadores y vistas
  04_seed.sql              Datos iniciales (catálogos, roles y módulos)
  05 … 14                  Cambios posteriores, en orden
  99_run_all.sql           Ejecuta todos los anteriores en orden

apps/
  api/                     API FastAPI y sus pruebas (ver apps/api/README.md)
  web/                     Interfaz Next.js (ver apps/web/README.md)
  migration/               Herramienta de migración de datos `bomberos-migrate`

docs/
  ER.md                    Modelo de datos: diagramas
  diagramas/               Imágenes de los diagramas
  schema.dbml              Esquema completo para dbdiagram.io
  INSTALACION_LOCAL.md     Guía de instalación
  SECURITY.md              Revisión de seguridad

docker-compose.yml         Paquete de cuatro contenedores
```

## Modelo de datos

- **Diagramas:** [`docs/ER.md`](./docs/ER.md) reúne el modelo conceptual del sistema,
  el modelo entidad-relación en notación de Chen y el modelo lógico.
- **Vista interactiva:** importe [`docs/schema.dbml`](./docs/schema.dbml) en
  https://dbdiagram.io/d (File → Import → DBML).

![Modelo lógico general](./docs/diagramas/er_general.png)

## Esquemas (15)

| Esquema      | Tablas | Contenido                                                 |
|--------------|-------:|-----------------------------------------------------------|
| `core`       | 29 | Catálogos compartidos (jerarquías, cargos, estatus)           |
| `personal`   | 22 | Empleados, identidad, períodos de servicio e históricos       |
| `equipo`     | 16 | Equipo de protección, uniformes y radios                      |
| `ops`        | 13 | Guardias, permisos, vacaciones, comisiones y faltas           |
| `carrera`    | 12 | Ascensos, evaluaciones, cursos, reconocimientos y méritos     |
| `salud`      | 11 | Reposos, diagnósticos, médicos y lesiones                     |
| `seguridad`  | 10 | Usuarios, roles, módulos, permisos y sesiones                 |
| `org`        |  7 | Zonas, estaciones, áreas, divisiones y dependencias           |
| `documentos` |  6 | Expediente documental, actas y firmas autorizadas             |
| `beneficios` |  5 | Ayudas económicas y entregas                                  |
| `vivienda`   |  5 | Programas habitacionales y casos sociales                     |
| `egresos`    |  4 | Prejubilados, jubilados y fallecimientos                      |
| `geo`        |  3 | Estados, municipios y parroquias                              |
| `sys`        |  3 | Parámetros, versiones y feriados                              |
| `aud`        |  2 | Bitácora de accesos y de cambios                              |

## Decisiones de diseño

- **PostgreSQL 16** con las extensiones `pgcrypto`, `citext`, `pg_trgm`, `unaccent` y `btree_gist`.
- **Clave sustituta** `BIGINT IDENTITY` y unicidad de `(nacionalidad, cedula)` en los empleados.
- **Períodos de servicio** (`personal.periodos_servicio`) para registrar ingresos, egresos
  y reingresos; la fecha de primer ingreso no cambia.
- **Históricos con vigencia** para la jerarquía y la ubicación, con restricciones de
  exclusión temporal (`EXCLUDE`) que impiden períodos solapados.
- **Auditoría por disparadores** en `aud.log_cambios`, que guarda en JSONB la diferencia
  de cada cambio y excluye las columnas sensibles.
- **Borrado lógico** con papelera en las tablas del expediente.
- **Búsqueda por coincidencia parcial** de nombres con `pg_trgm` e índices GIN.

## Seguridad

- Contraseñas con bcrypt y tokens JWT de acceso y de refresco.
- Bloqueo de la cuenta tras cinco intentos fallidos.
- Cambio obligatorio de la contraseña en el primer inicio de sesión, impuesto por la API.
- Control de acceso por 10 roles, matriz de permisos por módulo y por recurso, y ámbitos
  por zona y estación.
- Bitácora de accesos (`aud.log_accesos`) y de cambios (`aud.log_cambios`).
- Detalle en [`docs/SECURITY.md`](./docs/SECURITY.md) y [`apps/api/README.md`](./apps/api/README.md).

## Instalación

Requisitos: PostgreSQL 16, Python 3.11 o superior y Node.js 18.17 o superior; o bien
Docker con Docker Compose. Los pasos completos están en
[`docs/INSTALACION_LOCAL.md`](./docs/INSTALACION_LOCAL.md).

Con Docker:

```powershell
$env:JWT_SECRET_KEY = (python -c "import secrets; print(secrets.token_urlsafe(64))")
$env:BOOTSTRAP_ADMIN_PASSWORD = "<contraseña inicial que usted elige>"
docker compose up -d --build
```

El repositorio no trae ninguna contraseña. La API crea la cuenta de administración al
arrancar, sólo si no existe ningún administrador, con la contraseña de
`BOOTSTRAP_ADMIN_PASSWORD`, y exige cambiarla en el primer inicio de sesión.

La documentación de la API (OpenAPI) queda en `http://localhost:8000/docs`.

## Pruebas

```bash
cd apps/api
python -m pytest
```

La suite tiene 102 pruebas automatizadas, 36 unitarias y 66 de integración contra
PostgreSQL. La integración continua (GitHub Actions) las ejecuta en cada cambio, junto
con la construcción de la interfaz y de las imágenes de Docker.

## Migración de datos

`apps/migration` contiene la herramienta `bomberos-migrate`, que traslada sólo los datos
de la aplicación anterior, acotados a una zona, y valida el origen contra el destino.
Incluye una réplica demostrativa con datos ficticios (`demo_legacy/`); ver
[`apps/migration/README.md`](./apps/migration/README.md).

## Estado

| Componente | Estado |
|---|---|
| Base de datos: 148 tablas en 15 esquemas | Completo |
| API: 295 endpoints en 16 routers | Completo |
| Interfaz: 60 páginas | Completo |
| Pruebas automatizadas: 102 | Aprobadas |
| Integración continua | Activa |
| Migración demostrativa de una zona | Ejecutada y validada |
| Ambiente de certificación | En línea |
