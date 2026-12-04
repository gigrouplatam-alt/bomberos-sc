"""Egreso y reingreso contra PostgreSQL real.

El egreso desde la ficha («Egresar», POST /funcionarios/{id}/cambiar-estatus)
debe cerrar el período de servicio vigente en la misma transacción y dejar
traza en la auditoría; el reingreso abre un período nuevo y conserva la fecha
de primer ingreso. Jubilación y fallecimiento ya cerraban el período por
personal.fn_registrar_egreso: se verifica que siguen haciéndolo.
"""

from tests.integration.conftest import ADMIN_USER


async def _periodos(pg, fid: int) -> list:
    return await pg.fetch(
        "SELECT id, numero_periodo, fecha_ingreso::text AS ingreso, "
        "fecha_egreso::text AS egreso, tipo_ingreso, tipo_egreso, motivo, base_legal, "
        "numero_resolucion FROM personal.periodos_servicio "
        "WHERE funcionario_id=$1 ORDER BY numero_periodo",
        fid,
    )


async def _estatus(pg, fid: int) -> tuple[str, str]:
    fila = await pg.fetchrow(
        "SELECT estatus::text AS e, fecha_primer_ingreso::text AS fpi "
        "FROM personal.funcionarios WHERE id=$1",
        fid,
    )
    return fila["e"], fila["fpi"]


async def _admin_id(pg) -> int:
    return await pg.fetchval("SELECT id FROM seguridad.usuarios WHERE usuario=$1", ADMIN_USER)


async def _egresar(client, headers, fid: int, fecha: str, **extra):
    body = {"estatus_nuevo": "EGRESADO", "fecha_efectiva": fecha, "motivo": "RENUNCIA"}
    body.update(extra)
    return await client.post(f"/funcionarios/{fid}/cambiar-estatus", headers=headers, json=body)


async def test_egresar_cierra_el_periodo_vigente_con_auditoria(
    client, pg, admin_headers, crear_funcionario
):
    f = await crear_funcionario(fecha_primer_ingreso="2015-03-01")
    fid = f["id"]
    r = await _egresar(
        client, admin_headers, fid, "2024-06-30",
        base_legal="Art. 78 Estatuto Funcionarial", resolucion="RES-2024-118",
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["estatus_nuevo"] == "EGRESADO"
    assert body["periodo_cerrado"]["numero_periodo"] == 1
    assert body["periodo_cerrado"]["tipo_egreso"] == "RENUNCIA"

    # Persistido: período cerrado con la fecha del egreso y su sustento.
    (p,) = await _periodos(pg, fid)
    assert p["egreso"] == "2024-06-30"
    assert p["tipo_egreso"] == "RENUNCIA"
    assert p["base_legal"] == "Art. 78 Estatuto Funcionarial"
    assert p["numero_resolucion"] == "RES-2024-118"
    assert await _estatus(pg, fid) == ("EGRESADO", "2015-03-01")

    mov = await pg.fetchrow(
        "SELECT tipo, estatus_anterior::text AS ant, estatus_nuevo::text AS nue, "
        "fecha_efectiva::text AS fe FROM ops.movimientos_estatus WHERE funcionario_id=$1",
        fid,
    )
    assert (mov["tipo"], mov["ant"], mov["nue"], mov["fe"]) == (
        "EGRESO", "ACTIVO", "EGRESADO", "2024-06-30",
    )

    # Auditoría: el cierre del período, el movimiento y el estatus con el actor.
    admin_id = await _admin_id(pg)
    cierre = await pg.fetchrow(
        "SELECT usuario_id, campos_cambiados::text AS cc FROM aud.log_cambios "
        "WHERE schema_name='personal' AND table_name='periodos_servicio' "
        "AND registro_id=$1 AND operacion='U' ORDER BY id DESC LIMIT 1",
        str(p["id"]),
    )
    assert cierre is not None and cierre["usuario_id"] == admin_id
    assert "fecha_egreso" in cierre["cc"]
    assert await pg.fetchval(
        "SELECT count(*) FROM aud.log_cambios WHERE schema_name='ops' "
        "AND table_name='movimientos_estatus' AND operacion='I' AND usuario_id=$1 "
        "AND valor_nuevo->>'funcionario_id' = $2",
        admin_id, str(fid),
    ) == 1
    estatus_aud = await pg.fetchrow(
        "SELECT usuario_id FROM aud.log_cambios WHERE schema_name='personal' "
        "AND table_name='funcionarios' AND registro_id=$1 AND operacion='U' "
        "AND campos_cambiados ? 'estatus' ORDER BY id DESC LIMIT 1",
        str(fid),
    )
    assert estatus_aud is not None and estatus_aud["usuario_id"] == admin_id


async def test_egreso_desde_suspension_y_tipo_explicito(
    client, pg, admin_headers, crear_funcionario
):
    fid = (await crear_funcionario(fecha_primer_ingreso="2018-01-10"))["id"]
    r = await client.post(
        f"/funcionarios/{fid}/cambiar-estatus",
        headers=admin_headers,
        json={"estatus_nuevo": "SUSPENDIDO", "fecha_efectiva": "2023-05-02"},
    )
    assert r.status_code == 200
    # La suspensión no cierra el período.
    assert (await _periodos(pg, fid))[0]["egreso"] is None

    r = await _egresar(
        client, admin_headers, fid, "2023-09-15", motivo="DESTITUCION", tipo_egreso="DESPIDO"
    )
    assert r.status_code == 200, r.text
    (p,) = await _periodos(pg, fid)
    assert (p["egreso"], p["tipo_egreso"]) == ("2023-09-15", "DESPIDO")
    assert (await _estatus(pg, fid))[0] == "EGRESADO"


async def test_egreso_con_fecha_anterior_al_ingreso_no_cambia_nada(
    client, pg, admin_headers, crear_funcionario
):
    fid = (await crear_funcionario(fecha_primer_ingreso="2021-04-01"))["id"]
    r = await _egresar(client, admin_headers, fid, "2021-03-31")
    assert r.status_code == 422
    assert "2021-04-01" in r.json()["detail"]
    (p,) = await _periodos(pg, fid)
    assert p["egreso"] is None
    assert (await _estatus(pg, fid))[0] == "ACTIVO"
    assert await pg.fetchval(
        "SELECT count(*) FROM ops.movimientos_estatus WHERE funcionario_id=$1", fid
    ) == 0


async def test_egresado_no_vuelve_al_servicio_por_cambio_de_estatus(
    client, pg, admin_headers, crear_funcionario
):
    fid = (await crear_funcionario(fecha_primer_ingreso="2016-07-01"))["id"]
    assert (await _egresar(client, admin_headers, fid, "2022-01-31")).status_code == 200
    for nuevo in ("ACTIVO", "SUSPENDIDO"):
        r = await client.post(
            f"/funcionarios/{fid}/cambiar-estatus",
            headers=admin_headers,
            json={"estatus_nuevo": nuevo},
        )
        assert r.status_code == 409, r.text
        assert "reingreso" in r.json()["detail"]
    assert (await _estatus(pg, fid))[0] == "EGRESADO"
    assert len(await _periodos(pg, fid)) == 1


async def test_reingreso_abre_nuevo_periodo_y_conserva_el_primer_ingreso(
    client, pg, admin_headers, crear_funcionario
):
    fid = (await crear_funcionario(fecha_primer_ingreso="2012-02-15"))["id"]
    assert (await _egresar(client, admin_headers, fid, "2020-12-31")).status_code == 200

    r = await client.post(
        f"/funcionarios/{fid}/reingreso",
        headers=admin_headers,
        json={
            "fecha_ingreso": "2023-02-01",
            "motivo": "Reingreso por concurso",
            "resolucion": "RES-2023-007",
            "base_legal": "Art. 40 Ley del Estatuto de la Función Pública",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["numero_periodo"] == 2
    assert body["estatus_anterior"] == "EGRESADO"
    assert body["estatus"] == "ACTIVO"
    assert body["fecha_primer_ingreso"] == "2012-02-15"

    p1, p2 = await _periodos(pg, fid)
    assert (p1["ingreso"], p1["egreso"]) == ("2012-02-15", "2020-12-31")
    assert (p2["ingreso"], p2["egreso"], p2["tipo_ingreso"]) == ("2023-02-01", None, "REINGRESO")
    assert p2["numero_resolucion"] == "RES-2023-007"
    assert p2["base_legal"] == "Art. 40 Ley del Estatuto de la Función Pública"
    assert await _estatus(pg, fid) == ("ACTIVO", "2012-02-15")

    admin_id = await _admin_id(pg)
    alta = await pg.fetchrow(
        "SELECT usuario_id FROM aud.log_cambios WHERE schema_name='personal' "
        "AND table_name='periodos_servicio' AND registro_id=$1 AND operacion='I'",
        str(p2["id"]),
    )
    assert alta is not None and alta["usuario_id"] == admin_id
    mov = await pg.fetchrow(
        "SELECT tipo, estatus_anterior::text AS ant, estatus_nuevo::text AS nue, "
        "fecha_efectiva::text AS fe FROM ops.movimientos_estatus "
        "WHERE funcionario_id=$1 ORDER BY id DESC LIMIT 1",
        fid,
    )
    assert (mov["tipo"], mov["ant"], mov["nue"], mov["fe"]) == (
        "REACTIVACION", "EGRESADO", "ACTIVO", "2023-02-01",
    )

    # Un segundo egreso cierra el período 2 y deja intacto el 1.
    assert (await _egresar(client, admin_headers, fid, "2025-01-15")).status_code == 200
    p1, p2 = await _periodos(pg, fid)
    assert p1["egreso"] == "2020-12-31" and p2["egreso"] == "2025-01-15"
    assert await _estatus(pg, fid) == ("EGRESADO", "2012-02-15")


async def test_reingreso_el_mismo_dia_del_egreso_respeta_la_exclusion(
    client, pg, admin_headers, crear_funcionario
):
    """Los períodos son [ingreso, egreso): reingresar el día del egreso no solapa."""
    fid = (await crear_funcionario(fecha_primer_ingreso="2019-05-05"))["id"]
    assert (await _egresar(client, admin_headers, fid, "2024-03-01")).status_code == 200
    r = await client.post(
        f"/funcionarios/{fid}/reingreso",
        headers=admin_headers,
        json={"fecha_ingreso": "2024-03-01", "tipo_ingreso": "REINCORPORACION"},
    )
    assert r.status_code == 201, r.text
    assert [p["tipo_ingreso"] for p in await _periodos(pg, fid)] == ["INGRESO", "REINCORPORACION"]


async def test_reingreso_rechazado_sin_cambios(client, pg, admin_headers, crear_funcionario):
    fid = (await crear_funcionario(fecha_primer_ingreso="2017-08-01"))["id"]

    # Activo: ya tiene período vigente.
    r = await client.post(
        f"/funcionarios/{fid}/reingreso", headers=admin_headers,
        json={"fecha_ingreso": "2024-01-01"},
    )
    assert r.status_code == 409

    # Fecha anterior al último egreso.
    assert (await _egresar(client, admin_headers, fid, "2022-06-30")).status_code == 200
    r = await client.post(
        f"/funcionarios/{fid}/reingreso", headers=admin_headers,
        json={"fecha_ingreso": "2022-06-29"},
    )
    assert r.status_code == 422
    assert "2022-06-30" in r.json()["detail"]

    # Inexistente.
    r = await client.post(
        "/funcionarios/999999999/reingreso", headers=admin_headers,
        json={"fecha_ingreso": "2024-01-01"},
    )
    assert r.status_code == 404

    assert len(await _periodos(pg, fid)) == 1
    assert (await _estatus(pg, fid))[0] == "EGRESADO"


async def test_jubilacion_cierra_periodo_y_admite_reincorporacion(
    client, pg, admin_headers, crear_funcionario
):
    fid = (await crear_funcionario(fecha_primer_ingreso="1999-09-01"))["id"]
    r = await client.post(
        "/egresos/jubilados",
        headers=admin_headers,
        json={"funcionario_id": fid, "fecha_jubilacion": "2024-09-01",
              "tipo_jubilacion": "ORDINARIA"},
    )
    assert r.status_code == 201, r.text
    (p,) = await _periodos(pg, fid)
    assert (p["egreso"], p["tipo_egreso"]) == ("2024-09-01", "JUBILACION")
    assert (await _estatus(pg, fid))[0] == "JUBILADO"

    r = await client.post(
        f"/funcionarios/{fid}/reingreso",
        headers=admin_headers,
        json={"fecha_ingreso": "2025-02-01", "tipo_ingreso": "REINCORPORACION"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["estatus_anterior"] == "JUBILADO"
    assert await _estatus(pg, fid) == ("ACTIVO", "1999-09-01")


async def test_fallecimiento_cierra_periodo_y_no_admite_reingreso(
    client, pg, admin_headers, crear_funcionario
):
    fid = (await crear_funcionario(fecha_primer_ingreso="2010-01-04"))["id"]
    r = await client.post(
        "/egresos/fallecimientos",
        headers=admin_headers,
        json={"funcionario_id": fid, "fecha_fallecimiento": "2024-11-20"},
    )
    assert r.status_code == 201, r.text
    (p,) = await _periodos(pg, fid)
    assert (p["egreso"], p["tipo_egreso"]) == ("2024-11-20", "FALLECIMIENTO")
    assert (await _estatus(pg, fid))[0] == "FALLECIDO"

    r = await client.post(
        f"/funcionarios/{fid}/reingreso", headers=admin_headers,
        json={"fecha_ingreso": "2025-01-01"},
    )
    assert r.status_code == 409
    r = await client.post(
        f"/funcionarios/{fid}/cambiar-estatus", headers=admin_headers,
        json={"estatus_nuevo": "ACTIVO"},
    )
    assert r.status_code == 409
    assert len(await _periodos(pg, fid)) == 1


async def test_reingreso_restringido_a_roles_de_movimientos(
    client, pg, admin_headers, crear_funcionario, crear_usuario, headers_de
):
    fid = (await crear_funcionario(fecha_primer_ingreso="2014-10-10"))["id"]
    assert (await _egresar(client, admin_headers, fid, "2021-10-10")).status_code == 200

    consulta = await headers_de(await crear_usuario("CONSULTA"))
    r = await client.post(
        f"/funcionarios/{fid}/reingreso", headers=consulta, json={"fecha_ingreso": "2024-01-08"}
    )
    assert r.status_code == 403
    assert len(await _periodos(pg, fid)) == 1

    rrhh = await headers_de(await crear_usuario("RRHH"))
    r = await client.post(
        f"/funcionarios/{fid}/reingreso", headers=rrhh, json={"fecha_ingreso": "2024-01-08"}
    )
    assert r.status_code == 201, r.text
    assert len(await _periodos(pg, fid)) == 2
