# Modelo de datos

Los diagramas de esta página se generaron a partir del esquema real de la base de
datos (`sql/`): 148 tablas en 15 esquemas, con 257 claves foráneas.

Para una vista interactiva, con acercamiento y exportación, importe
[`schema.dbml`](./schema.dbml) en https://dbdiagram.io/d (File → Import → DBML).
La definición completa de cada tabla está en `sql/01_base.sql` y `sql/02_dominio.sql`.

## 1. Modelo conceptual del sistema

![Modelo conceptual del sistema](./diagramas/modelo_conceptual_sistema.png)

## 2. Modelo entidad-relación (notación de Chen)

Entidades principales del dominio, sus relaciones y las entidades débiles.

![Modelo entidad-relación en notación de Chen](./diagramas/er_conceptual_chen.png)

## 3. Modelo lógico: esquemas y relaciones entre ellos

![Modelo lógico general](./diagramas/er_general.png)

## 4. Modelo lógico del núcleo de personal y de la estructura organizativa

![Modelo lógico del núcleo de personal](./diagramas/er_nucleo.png)

## 5. Componentes y contenedores

![Componentes y contenedores](./diagramas/componentes_contenedores.png)

## Tablas por esquema

| Esquema | Tablas | Contenido |
|---|---|---|
| `core` | 29 | Catálogos compartidos (jerarquías, cargos, estatus, parentescos) |
| `personal` | 22 | Empleados, identidad, períodos de servicio e históricos |
| `equipo` | 16 | Equipo de protección, uniformes y radios |
| `ops` | 13 | Guardias, permisos, vacaciones, comisiones y faltas |
| `carrera` | 12 | Ascensos, evaluaciones, cursos, reconocimientos y méritos |
| `salud` | 11 | Reposos, diagnósticos, médicos y lesiones |
| `seguridad` | 10 | Usuarios, roles, módulos, permisos y sesiones |
| `org` | 7 | Zonas, estaciones, áreas, divisiones y dependencias |
| `documentos` | 6 | Expediente documental, actas y firmas autorizadas |
| `beneficios` | 5 | Ayudas económicas y entregas |
| `vivienda` | 5 | Programas habitacionales y casos sociales |
| `egresos` | 4 | Prejubilados, jubilados y fallecimientos |
| `geo` | 3 | Estados, municipios y parroquias |
| `sys` | 3 | Parámetros, versiones y feriados |
| `aud` | 2 | Bitácora de accesos y de cambios |
| **Total** | **148** | |
