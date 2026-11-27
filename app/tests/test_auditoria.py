"""
Tests de la bitácora de auditoría (middleware + service + API admin).

Comprueban: qué se registra y qué NO (secretos/documentos), permisos solo admin,
filtros, resumen, cadena de hashes (detección de alteraciones y borrados),
inmutabilidad (sin rutas de escritura) y neutralización de fórmulas en el CSV.
"""
from datetime import date, datetime, timedelta

import pytest

from app.middleware.auditoria import buscar_ruta
from app.models.auditoria import Auditoria
from app.services.auditoria_service import AuditoriaService, calcular_hash

API = "/api/v1/auditoria"


@pytest.fixture()
def ctx(env, usuarios_base):
    u = usuarios_base
    return {"env": env, "c": env.client, "h": env.auth_header(u["doctor"].id, "usuario"),
            "a": env.auth_header(u["admin"].id, "admin"), **u}


def _eventos(env, **filtro):
    db = env.new_session()
    try:
        return db.query(Auditoria).filter_by(**filtro).order_by(Auditoria.id).all()
    finally:
        db.close()


def _paciente(c, h, doc="DOC-AUD-1"):
    r = c.post("/api/v1/pacientes/", headers=h, json={
        "documento_identidad": doc, "apellido_paterno": "Secreto", "nombres": "Nombre Privado",
        "fecha_nacimiento": "1980-05-05", "sexo": "M"})
    assert r.status_code == 201, r.text
    return r.json()


# ── Catálogo de rutas ──────────────────────────────────────────────────────
def test_catalogo_reconoce_rutas_y_extrae_id():
    ruta, ident = buscar_ruta("GET", "/api/v1/evaluaciones/12/fua")
    assert ruta[0] == "descargar" and ident == 12
    ruta, ident = buscar_ruta("PATCH", "/api/v1/seguimiento/controles/7/completar")
    assert ruta[0] == "editar" and ident == 7
    assert buscar_ruta("GET", "/api/v1/auth/me") is None
    assert buscar_ruta("GET", "/health") is None
    assert buscar_ruta("GET", "/api/v1/reportes/dashboard") is None
    assert buscar_ruta("GET", "/api/v1/auditoria/eventos") is None  # listar no se audita a sí mismo


# ── Login ──────────────────────────────────────────────────────────────────
def test_login_exitoso_registra_usuario_sin_token_ni_clave(ctx):
    c, env = ctx["c"], ctx["env"]
    r = c.post("/api/v1/auth/login", json={"email": "doctor@test.com", "password": "doctor123"})
    assert r.status_code == 200
    e = _eventos(env, accion="login")[0]
    assert e.usuario_id == ctx["doctor"].id and e.usuario == "Dr. Test" and e.exito is True
    volcado = " ".join(str(v) for v in vars(e).values())
    assert "doctor123" not in volcado and r.json()["access_token"] not in volcado


def test_login_fallido_registra_correo_intentado(ctx):
    c, env = ctx["c"], ctx["env"]
    r = c.post("/api/v1/auth/login", json={"email": "doctor@test.com", "password": "mala-clave-xyz"})
    assert r.status_code == 401
    e = _eventos(env, accion="login_fallido")[0]
    assert e.exito is False and e.codigo_estado == 401 and e.usuario_id is None
    assert "doctor@test.com" in e.detalle
    assert "mala-clave-xyz" not in " ".join(str(v) for v in vars(e).values())


def test_login_fallido_con_campo_que_no_es_correo_no_guarda_texto(ctx):
    ctx["c"].post("/api/v1/auth/login", json={"email": "esto-parece-una-clave", "password": "x"})
    e = _eventos(ctx["env"], accion="login_fallido")
    # 422 (correo inválido) o 401: en ambos casos el texto no se guarda
    assert all(ev.detalle is None for ev in e)


# ── Registro de acciones ───────────────────────────────────────────────────
def test_crear_paciente_registra_id_de_respuesta_sin_datos_personales(ctx):
    p = _paciente(ctx["c"], ctx["h"])
    e = _eventos(ctx["env"], accion="crear", modulo="pacientes")[0]
    assert e.entidad == "paciente" and e.entidad_id == p["id"]
    assert e.usuario_id == ctx["doctor"].id and e.rol == "usuario"
    volcado = " ".join(str(v) for v in vars(e).values())
    for privado in ("DOC-AUD-1", "Secreto", "Nombre Privado"):
        assert privado not in volcado


def test_consulta_por_documento_enmascara_el_documento(ctx):
    _paciente(ctx["c"], ctx["h"], "DOC-MASK-9")
    r = ctx["c"].get("/api/v1/pacientes/by-documento/DOC-MASK-9", headers=ctx["h"])
    assert r.status_code == 200
    e = _eventos(ctx["env"], accion="consultar", modulo="pacientes")[-1]
    assert "DOC-MASK-9" not in e.ruta and e.ruta.endswith("{documento}")
    assert e.entidad_id == r.json()["id"]


def test_consultar_ficha_y_editar_paciente(ctx):
    pid = ctx["paciente_doctor"].id
    assert ctx["c"].get(f"/api/v1/pacientes/{pid}", headers=ctx["h"]).status_code == 200
    e = _eventos(ctx["env"], accion="consultar")[0]
    assert e.entidad == "paciente" and e.entidad_id == pid


def test_accion_rechazada_queda_registrada_como_no_exitosa(ctx):
    r = ctx["c"].get("/api/v1/admin/usuarios", headers=ctx["h"])  # no admin → 403
    assert r.status_code == 403
    e = _eventos(ctx["env"], codigo_estado=403)[0]
    assert e.exito is False and e.usuario_id == ctx["doctor"].id and "rechazado" in e.descripcion


def test_peticion_sin_token_registra_usuario_nulo(ctx):
    assert ctx["c"].get("/api/v1/admin/usuarios").status_code == 401
    e = _eventos(ctx["env"], codigo_estado=401)[0]
    assert e.usuario_id is None


def test_token_falso_no_atribuye_usuario(ctx):
    ctx["c"].get("/api/v1/admin/usuarios", headers={"Authorization": "Bearer basura.basura.basura"})
    assert _eventos(ctx["env"], codigo_estado=401)[0].usuario_id is None


def test_admin_activar_y_desactivar_usuario(ctx):
    uid = ctx["enfermera"].id
    assert ctx["c"].put(f"/api/v1/admin/usuarios/{uid}/deactivate", headers=ctx["a"]).status_code == 200
    assert ctx["c"].put(f"/api/v1/admin/usuarios/{uid}/activate", headers=ctx["a"]).status_code == 200
    acciones = [e.accion for e in _eventos(ctx["env"], modulo="administracion")]
    assert acciones == ["desactivar", "activar"]


def test_rutas_fuera_del_catalogo_no_se_registran(ctx):
    ctx["c"].get("/health")
    ctx["c"].get("/api/v1/auth/me", headers=ctx["h"])
    ctx["c"].get("/api/v1/catalogos/distritos", headers=ctx["h"])
    assert _eventos(ctx["env"]) == []


# ── API: permisos ──────────────────────────────────────────────────────────
@pytest.mark.parametrize("ruta", ["/eventos", "/resumen", "/verificar", "/export"])
def test_solo_admin_accede(ctx, ruta):
    assert ctx["c"].get(API + ruta, headers=ctx["h"]).status_code == 403
    assert ctx["c"].get(API + ruta).status_code == 401
    assert ctx["c"].get(API + ruta, headers=ctx["a"]).status_code == 200


def test_no_hay_rutas_para_modificar_la_bitacora(ctx):
    for metodo in ("post", "put", "patch", "delete"):
        r = getattr(ctx["c"], metodo)(API + "/eventos", headers=ctx["a"])
        assert r.status_code in (404, 405)


# ── API: filtros y paginación ──────────────────────────────────────────────
def _sembrar(ctx):
    c, h = ctx["c"], ctx["h"]
    c.post("/api/v1/auth/login", json={"email": "doctor@test.com", "password": "doctor123"})
    c.post("/api/v1/auth/login", json={"email": "doctor@test.com", "password": "mal"})
    c.get(f"/api/v1/pacientes/{ctx['paciente_doctor'].id}", headers=h)
    c.get(f"/api/v1/pacientes/{ctx['paciente_doctor'].id}", headers=h)
    c.get("/api/v1/admin/usuarios", headers=h)  # 403


def test_listado_filtros_y_orden(ctx):
    _sembrar(ctx)
    a, c = ctx["a"], ctx["c"]
    todo = c.get(API + "/eventos", headers=a).json()
    assert todo["total"] == 5
    assert [e["id"] for e in todo["items"]] == sorted((e["id"] for e in todo["items"]), reverse=True)
    assert c.get(API + "/eventos?accion=consultar", headers=a).json()["total"] == 3
    assert c.get(API + "/eventos?exito=false", headers=a).json()["total"] == 2
    assert c.get(API + "/eventos?modulo=auth", headers=a).json()["total"] == 2
    assert c.get(API + f"/eventos?usuario_id={ctx["doctor"].id}", headers=a).json()["total"] == 4
    assert c.get(API + f"/eventos?entidad=paciente&entidad_id={ctx['paciente_doctor'].id}", headers=a).json()["total"] == 2
    assert c.get(API + "/eventos?q=Dr.%20Test", headers=a).json()["total"] == 4
    pag = c.get(API + "/eventos?limit=2&offset=4", headers=a).json()
    assert pag["total"] == 5 and len(pag["items"]) == 1


def test_filtro_de_fechas_incluye_el_dia_final(ctx):
    _sembrar(ctx)
    hoy = date.today().isoformat()
    ayer = (date.today() - timedelta(days=1)).isoformat()
    a, c = ctx["a"], ctx["c"]
    assert c.get(API + f"/eventos?desde={hoy}&hasta={hoy}", headers=a).json()["total"] == 5
    assert c.get(API + f"/eventos?hasta={ayer}", headers=a).json()["total"] == 0


def test_validaciones_400(ctx):
    a, c = ctx["a"], ctx["c"]
    assert c.get(API + "/eventos?desde=2026-02-02&hasta=2026-01-01", headers=a).status_code == 400
    assert c.get(API + "/eventos?accion=inventada", headers=a).status_code == 400
    assert c.get(API + "/resumen?dias=5", headers=a).status_code == 400
    assert c.get(API + "/eventos?limit=1000", headers=a).status_code == 422


# ── Resumen ────────────────────────────────────────────────────────────────
def test_resumen_cuenta_kpis_y_serie_completa(ctx):
    _sembrar(ctx)
    r = ctx["c"].get(API + "/resumen?dias=7", headers=ctx["a"]).json()
    assert r["total_eventos"] == 5 and r["accesos_fallidos"] == 1 and r["acciones_rechazadas"] == 2
    assert r["consultas_clinicas"] == 2 and r["usuarios_activos"] == 1
    assert len(r["serie_diaria"]) == 7 and r["serie_diaria"][-1]["total"] == 5
    assert {x["clave"] for x in r["por_modulo"]} == {"auth", "pacientes", "administracion"}
    assert r["por_usuario"][0]["clave"] == "Dr. Test"


def test_resumen_vacio(ctx):
    r = ctx["c"].get(API + "/resumen", headers=ctx["a"]).json()
    assert r["total_eventos"] == 0 and len(r["serie_diaria"]) == 30 and r["por_modulo"] == []


# ── Cadena de hashes ───────────────────────────────────────────────────────
def test_cadena_enlaza_y_verifica(ctx):
    _sembrar(ctx)
    evs = _eventos(ctx["env"])
    assert evs[0].hash_previo is None
    for ant, act in zip(evs, evs[1:]):
        assert act.hash_previo == ant.hash
    v = ctx["c"].get(API + "/verificar", headers=ctx["a"]).json()
    assert v["valido"] is True and v["verificados"] == 5 and v["primer_error_id"] is None


def test_verificar_detecta_registro_modificado(ctx):
    _sembrar(ctx)
    db = ctx["env"].new_session()
    ev = db.query(Auditoria).order_by(Auditoria.id).all()[2]
    ev_id = ev.id
    ev.usuario = "Otra Persona"
    db.commit(); db.close()
    v = ctx["c"].get(API + "/verificar", headers=ctx["a"]).json()
    assert v["valido"] is False and v["primer_error_id"] == ev_id and "modificado" in v["mensaje"]


def test_verificar_detecta_registro_borrado(ctx):
    _sembrar(ctx)
    db = ctx["env"].new_session()
    ids = [e.id for e in db.query(Auditoria).order_by(Auditoria.id).all()]
    db.query(Auditoria).filter(Auditoria.id == ids[1]).delete()
    db.commit(); db.close()
    v = ctx["c"].get(API + "/verificar", headers=ctx["a"]).json()
    assert v["valido"] is False and v["primer_error_id"] == ids[2] and "borrado" in v["mensaje"]


def test_verificar_bitacora_vacia_es_valida(ctx):
    v = ctx["c"].get(API + "/verificar", headers=ctx["a"]).json()
    assert v["valido"] is True and v["total"] == 0


def test_hash_es_determinista_y_sensible_a_cada_campo():
    base = dict(fecha=datetime(2026, 1, 1, 10, 0, 0, 999), usuario_id=1, usuario="A", rol="admin", accion="crear",
                modulo="pacientes", entidad="paciente", entidad_id=3, descripcion="d", metodo="POST", ruta="/x",
                codigo_estado=201, exito=True, ip="1.1.1.1", detalle=None)
    h = calcular_hash(None, Auditoria(**base))
    assert h == calcular_hash(None, Auditoria(**{**base, "fecha": datetime(2026, 1, 1, 10, 0, 0)}))  # sin microsegundos
    assert h != calcular_hash("x", Auditoria(**base))
    for campo, nuevo in (("usuario", "B"), ("entidad_id", 4), ("codigo_estado", 200), ("exito", False), ("ip", "2.2.2.2")):
        assert h != calcular_hash(None, Auditoria(**{**base, campo: nuevo}))


# ── Servicio ───────────────────────────────────────────────────────────────
def test_registrar_rechaza_accion_invalida(ctx):
    db = ctx["env"].new_session()
    with pytest.raises(ValueError):
        AuditoriaService(db).registrar(accion="hackear", modulo="x", descripcion="d", metodo="GET", ruta="/", codigo_estado=200)
    db.close()


def test_registrar_trunca_textos_largos(ctx):
    db = ctx["env"].new_session()
    e = AuditoriaService(db).registrar(accion="crear", modulo="m", descripcion="x" * 999, metodo="GET",
                                       ruta="/" + "r" * 999, codigo_estado=200, user_agent="u" * 999)
    db.commit()
    assert len(e.descripcion) == 255 and len(e.ruta) == 255 and len(e.user_agent) == 255
    db.close()


def test_auditar_no_rompe_la_api_si_falla_el_registro(ctx, monkeypatch):
    def falla(*a, **k):
        raise RuntimeError("bd caída")
    monkeypatch.setattr(AuditoriaService, "registrar", falla)
    r = ctx["c"].get(f"/api/v1/pacientes/{ctx['paciente_doctor'].id}", headers=ctx["h"])
    assert r.status_code == 200
    assert _eventos(ctx["env"]) == []


# ── CSV ────────────────────────────────────────────────────────────────────
def test_export_csv_con_filtros_y_auto_auditoria(ctx):
    _sembrar(ctx)
    r = ctx["c"].get(API + "/export?accion=consultar", headers=ctx["a"])
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    lineas = r.text.strip().splitlines()
    assert lineas[0].startswith("id,fecha,usuario_id") and len(lineas) == 4  # cabecera + 3 consultas
    assert not any("hash_previo" in x for x in lineas[:1])
    # exportar la bitácora también queda auditado
    assert len(_eventos(ctx["env"], accion="exportar", modulo="auditoria")) == 1


def test_csv_neutraliza_formulas(ctx):
    db = ctx["env"].new_session()
    AuditoriaService(db).registrar(accion="crear", modulo="m", descripcion="=CMD()", metodo="GET", ruta="/",
                                   codigo_estado=200, usuario="@evil")
    db.commit(); db.close()
    texto = ctx["c"].get(API + "/export", headers=ctx["a"]).text
    assert "'=CMD()" in texto and "'@evil" in texto
