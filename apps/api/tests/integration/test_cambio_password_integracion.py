"""RF-02: el cambio de contraseña pendiente se impone en el SERVIDOR.

Mientras `seguridad.usuarios.debe_cambiar_password` esté activo, la API rechaza
con 403 (código CAMBIO_PASSWORD_REQUERIDO) toda petición autenticada salvo
/auth/me, /auth/change-password, /auth/refresh y /auth/logout. Al cambiar la
contraseña por una que cumpla la política, el indicador se apaga.
"""

import pytest

from tests.integration.conftest import CLAVE_PRUEBA, bearer, cedula_aleatoria, login

CODIGO = "CAMBIO_PASSWORD_REQUERIDO"
CLAVE_NUEVA = "Nueva#Clave2027"


def _es_bloqueo_rf02(r) -> bool:
    return (
        r.status_code == 403
        and r.json().get("codigo") == CODIGO
        and r.headers.get("x-codigo-error") == CODIGO
    )


async def _indicador(pg, usuario_id: int) -> bool:
    return await pg.fetchval(
        "SELECT debe_cambiar_password FROM seguridad.usuarios WHERE id=$1", usuario_id
    )


async def test_cuenta_nueva_nace_con_cambio_pendiente_y_el_login_lo_informa(
    client, pg, crear_usuario
):
    u = await crear_usuario("CONSULTA", cambio_pendiente=True)
    assert await _indicador(pg, u["id"]) is True

    r = await login(client, u["usuario"], u["clave"])
    assert r.status_code == 200
    assert r.json()["debe_cambiar_password"] is True


async def test_login_sin_cambio_pendiente_lo_informa_en_falso(client, crear_usuario):
    u = await crear_usuario("CONSULTA")
    r = await login(client, u["usuario"], u["clave"])
    assert r.status_code == 200
    assert r.json()["debe_cambiar_password"] is False


@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [
        ("GET", "/funcionarios"),
        ("GET", "/dashboard"),
        ("GET", "/salud/reposos"),
        ("GET", "/catalogos/jerarquias"),
        ("GET", "/egresos/jubilados"),
        ("GET", "/admin/permisos-recursos"),
    ],
)
async def test_con_cambio_pendiente_el_resto_de_la_api_responde_403(
    client, crear_usuario, metodo, ruta
):
    u = await crear_usuario("RRHH", cambio_pendiente=True)
    token = (await login(client, u["usuario"], u["clave"])).json()["access_token"]
    r = await client.request(metodo, ruta, headers=bearer(token))
    assert _es_bloqueo_rf02(r), (ruta, r.status_code, r.text)
    assert "cambiar su contraseña" in r.json()["detail"]


async def test_con_cambio_pendiente_no_se_escribe_nada(client, pg, crear_usuario):
    """Un RRHH con el cambio pendiente no puede crear empleados aunque su rol
    lo permita: la petición se corta antes de llegar a la BD."""
    u = await crear_usuario("RRHH", cambio_pendiente=True)
    token = (await login(client, u["usuario"], u["clave"])).json()["access_token"]
    cedula = cedula_aleatoria()
    r = await client.post(
        "/funcionarios",
        headers=bearer(token),
        json={
            "nacionalidad": "V",
            "cedula": cedula,
            "apellidos": "Bloqueado",
            "nombres": "Rf02",
            "fecha_primer_ingreso": "2020-01-15",
        },
    )
    assert _es_bloqueo_rf02(r)
    assert await pg.fetchval(
        "SELECT count(*) FROM personal.funcionarios WHERE cedula = $1", cedula
    ) == 0


async def test_admin_con_cambio_pendiente_tampoco_administra(client, crear_usuario):
    u = await crear_usuario("ADMIN", cambio_pendiente=True)
    token = (await login(client, u["usuario"], u["clave"])).json()["access_token"]
    for ruta in ("/admin/usuarios", "/health/db-diag"):
        r = await client.get(ruta, headers=bearer(token))
        assert _es_bloqueo_rf02(r), (ruta, r.status_code, r.text)


async def test_endpoints_permitidos_con_cambio_pendiente(client, pg, crear_usuario):
    u = await crear_usuario("CONSULTA", cambio_pendiente=True)
    tokens = (await login(client, u["usuario"], u["clave"])).json()

    # Identidad propia.
    me = await client.get("/auth/me", headers=bearer(tokens["access_token"]))
    assert me.status_code == 200
    assert me.json()["usuario"] == u["usuario"]
    assert me.json()["debe_cambiar_password"] is True

    # Renovación del token: se entrega, pero el nuevo token sigue limitado.
    r = await client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200
    assert r.json()["debe_cambiar_password"] is True
    nuevo = r.json()["access_token"]
    assert _es_bloqueo_rf02(await client.get("/funcionarios", headers=bearer(nuevo)))

    # Cierre de sesión.
    r = await client.post("/auth/logout", headers=bearer(nuevo))
    assert r.status_code == 204
    assert await pg.fetchval(
        "SELECT count(*) FROM aud.log_accesos WHERE usuario_id=$1 AND tipo_evento='LOGOUT'",
        u["id"],
    ) == 1


@pytest.mark.parametrize(
    "debil",
    ["Corta#1a", "sinmayuscula#2027", "SINMINUSCULA#2027", "SinDigitos#Clave", "SinEspecial2027"],
)
async def test_clave_que_no_cumple_la_politica_no_apaga_el_indicador(
    client, pg, crear_usuario, debil
):
    u = await crear_usuario("CONSULTA", cambio_pendiente=True)
    token = (await login(client, u["usuario"], u["clave"])).json()["access_token"]
    r = await client.post(
        "/auth/change-password",
        headers=bearer(token),
        json={"password_actual": CLAVE_PRUEBA, "password_nuevo": debil},
    )
    assert r.status_code == 422
    assert "contraseña" in r.text
    assert await _indicador(pg, u["id"]) is True
    assert _es_bloqueo_rf02(await client.get("/funcionarios", headers=bearer(token)))


async def test_clave_actual_incorrecta_o_repetida_no_apaga_el_indicador(
    client, pg, crear_usuario
):
    u = await crear_usuario("CONSULTA", cambio_pendiente=True)
    token = (await login(client, u["usuario"], u["clave"])).json()["access_token"]

    r = await client.post(
        "/auth/change-password",
        headers=bearer(token),
        json={"password_actual": "NoEsLaClave#1", "password_nuevo": CLAVE_NUEVA},
    )
    assert r.status_code == 400
    r = await client.post(
        "/auth/change-password",
        headers=bearer(token),
        json={"password_actual": CLAVE_PRUEBA, "password_nuevo": CLAVE_PRUEBA},
    )
    assert r.status_code == 400
    assert "distinta" in r.json()["detail"]
    assert await _indicador(pg, u["id"]) is True


async def test_cambio_valido_apaga_el_indicador_y_habilita_la_api(client, pg, crear_usuario):
    u = await crear_usuario("CONSULTA", cambio_pendiente=True)
    token = (await login(client, u["usuario"], u["clave"])).json()["access_token"]
    assert _es_bloqueo_rf02(await client.get("/funcionarios", headers=bearer(token)))

    r = await client.post(
        "/auth/change-password",
        headers=bearer(token),
        json={"password_actual": CLAVE_PRUEBA, "password_nuevo": CLAVE_NUEVA},
    )
    assert r.status_code == 204

    # Persistido (otra conexión) y auditado con el actor.
    assert await _indicador(pg, u["id"]) is False
    cambio = await pg.fetchrow(
        "SELECT usuario_id, campos_cambiados::text AS cc FROM aud.log_cambios "
        "WHERE schema_name='seguridad' AND table_name='usuarios' AND registro_id=$1 "
        "AND campos_cambiados ? 'debe_cambiar_password' ORDER BY id DESC LIMIT 1",
        str(u["id"]),
    )
    assert cambio is not None and cambio["usuario_id"] == u["id"]
    assert await pg.fetchval(
        "SELECT count(*) FROM aud.log_accesos WHERE usuario_id=$1 "
        "AND tipo_evento='CAMBIO_PASSWORD'",
        u["id"],
    ) == 1

    # El mismo token ya opera: el indicador se lee de la BD en cada petición.
    assert (await client.get("/funcionarios", headers=bearer(token))).status_code == 200
    # Y el siguiente inicio de sesión ya no lo informa.
    r = await login(client, u["usuario"], CLAVE_NUEVA)
    assert r.status_code == 200 and r.json()["debe_cambiar_password"] is False


async def test_restablecimiento_por_admin_vuelve_a_exigir_el_cambio(
    client, crear_usuario, admin_headers
):
    """Un token emitido ANTES del restablecimiento queda limitado de inmediato."""
    u = await crear_usuario("CONSULTA")
    token = (await login(client, u["usuario"], u["clave"])).json()["access_token"]
    assert (await client.get("/funcionarios", headers=bearer(token))).status_code == 200

    r = await client.post(
        f"/admin/usuarios/{u['id']}/reset-password",
        headers=admin_headers,
        json={"password_nuevo": "Temporal#2027x", "debe_cambiar_password": True},
    )
    assert r.status_code == 204
    assert _es_bloqueo_rf02(await client.get("/funcionarios", headers=bearer(token)))
