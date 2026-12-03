"""
Tests del módulo de seguimiento (app/api/v1/seguimiento.py).

Se siembran evaluaciones con fechas e índices conocidos para comprobar:
plazos sugeridos por banda, validaciones al programar, cambios de estado,
orden de la cola de prioridad, brechas (banda alta sin control), detección
de deterioro, evolución del paciente e indicadores.
"""
from datetime import date, datetime, time, timedelta

import pytest

from app.models.atencion import Atencion
from app.models.control import Control
from app.models.distrito import Distrito
from app.models.evaluacion import Evaluacion

HOY = date.today()


def _d(dias: int) -> date:
    """Fecha relativa a hoy (negativo = pasado)."""
    return HOY + timedelta(days=dias)


def _evaluar(db, paciente_id, usuario_id, *, hace, banda, indice, edad=50):
    e = Evaluacion(
        paciente_id=paciente_id, usuario_id=usuario_id, edad=edad, presion_alta=False, colesterol_alto=False,
        tabaquismo=False, actividad_fisica=True, antecedente_acv=False, diabetes=False, salud_general=3,
        dificultad_para_caminar=False, probabilidad=indice, clasificacion=banda, modelo_version="test",
        created_at=datetime.combine(_d(-hace), time(10, 0)),
    )
    db.add(e)
    db.flush()
    return e.id


def _control(db, paciente_id, usuario_id, *, fecha, estado="pendiente", banda=None, motivo="Control",
             realizado=None):
    c = Control(paciente_id=paciente_id, usuario_id=usuario_id, responsable_id=usuario_id, fecha_programada=fecha,
                motivo=motivo, banda_origen=banda, estado=estado, fecha_realizada=realizado)
    db.add(c)
    db.flush()
    return c.id


@pytest.fixture()
def base(env, usuarios_base):
    u = usuarios_base
    return {"h": env.auth_header(u["doctor"].id, "usuario"), "a": env.auth_header(u["admin"].id, "admin"), **u}


@pytest.fixture()
def escenario(env, base):
    """
    Juan  : eval hace 20d bajo 0.10 → hace 2d alto 0.75   (deterioro: sube de banda), SIN control → brecha
    Maria : eval hace 30d moderado 0.50 → hace 1d moderado 0.54 (estable), control VENCIDO hace 5d
    Legacy: eval hace 1d alto 0.70, control para HOY
    """
    b = base
    with env.new_session() as db:
        cayma = Distrito(nombre="Cayma")
        db.add(cayma)
        db.flush()
        db.get(type(b["paciente_doctor"]), b["paciente_doctor"].id).distrito_id = cayma.id
        d, j, m, l = b["doctor"].id, b["paciente_doctor"].id, b["paciente_enfermera"].id, b["paciente_legacy"].id
        _evaluar(db, j, d, hace=20, banda="bajo", indice=0.10)
        _evaluar(db, j, d, hace=2, banda="alto", indice=0.75)
        _evaluar(db, m, d, hace=30, banda="moderado", indice=0.50)
        _evaluar(db, m, d, hace=1, banda="moderado", indice=0.54)
        _evaluar(db, l, d, hace=1, banda="alto", indice=0.70)
        _control(db, m, d, fecha=_d(-5), banda="moderado", motivo="Control de presión")
        _control(db, l, d, fecha=_d(0), banda="alto", motivo="Revisión de riesgo alto")
        db.commit()
    return b


def _get(env, ruta, h, **params):
    return env.client.get(f"/api/v1/seguimiento{ruta}", headers=h, params=params)


# ── Autenticación ───────────────────────────────────────────────────────
@pytest.mark.parametrize("ruta", ["/cola", "/brechas", "/deterioro", "/indicadores", "/controles"])
def test_exige_autenticacion(env, ruta):
    assert env.client.get(f"/api/v1/seguimiento{ruta}").status_code == 401


# ── Sugerencia de plazo ─────────────────────────────────────────────────
@pytest.mark.parametrize("banda,plazo", [("alto", 7), ("moderado", 30), ("bajo", 90)])
def test_sugerencia_segun_banda(env, base, banda, plazo):
    with env.new_session() as db:
        _evaluar(db, base["paciente_doctor"].id, base["doctor"].id, hace=0, banda=banda, indice=0.5)
        db.commit()
    r = _get(env, "/sugerencia", base["h"], paciente_id=base["paciente_doctor"].id)
    assert r.status_code == 200
    j = r.json()
    assert j["banda"] == banda and j["plazo_dias"] == plazo
    assert j["fecha_sugerida"] == _d(plazo).isoformat()


def test_sugerencia_no_propone_fecha_pasada(env, base):
    with env.new_session() as db:                      # evaluado hace 30 días, banda alta → ya venció
        _evaluar(db, base["paciente_doctor"].id, base["doctor"].id, hace=30, banda="alto", indice=0.8)
        db.commit()
    j = _get(env, "/sugerencia", base["h"], paciente_id=base["paciente_doctor"].id).json()
    assert j["fecha_sugerida"] == HOY.isoformat()


def test_sugerencia_sin_evaluaciones_y_paciente_inexistente(env, base):
    j = _get(env, "/sugerencia", base["h"], paciente_id=base["paciente_doctor"].id).json()
    assert j["banda"] is None and j["plazo_dias"] == 30
    assert _get(env, "/sugerencia", base["h"], paciente_id=99999).status_code == 404


def test_sugerencia_salta_dias_con_control(env, base):
    with env.new_session() as db:
        _evaluar(db, base["paciente_doctor"].id, base["doctor"].id, hace=0, banda="alto", indice=0.8)
        _control(db, base["paciente_doctor"].id, base["doctor"].id, fecha=_d(7))
        db.commit()
    j = _get(env, "/sugerencia", base["h"], paciente_id=base["paciente_doctor"].id).json()
    assert j["fecha_sugerida"] == _d(8).isoformat() and j["pendiente_existente"] == _d(7).isoformat()


# ── Crear controles ─────────────────────────────────────────────────────
def _crear(env, h, **datos):
    return env.client.post("/api/v1/seguimiento/controles", headers=h, json=datos)


def test_crear_control_hereda_banda_y_responsable(env, escenario):
    r = _crear(env, escenario["h"], paciente_id=escenario["paciente_doctor"].id, fecha_programada=_d(7).isoformat(),
               motivo="  Control   de presión ")
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["estado"] == "pendiente" and j["banda_origen"] == "alto" and j["vencido"] is False
    assert j["motivo"] == "Control de presión"
    assert j["responsable"] == "Dr. Test" and j["creado_por"] == "Dr. Test"


@pytest.mark.parametrize("cambio,texto", [
    ({"fecha_programada": _d(-1).isoformat()}, "anterior a hoy"),
    ({"fecha_programada": _d(900).isoformat()}, "2 años"),
    ({"paciente_id": 99999}, "no existe"),
    ({"evaluacion_id": 99999}, "evaluación"),
    ({"atencion_id": 99999}, "atención"),
    ({"responsable_id": 99999}, "responsable"),
])
def test_crear_control_validaciones(env, escenario, cambio, texto):
    datos = {"paciente_id": escenario["paciente_doctor"].id, "fecha_programada": _d(5).isoformat(), "motivo": "Control"}
    datos.update(cambio)
    r = _crear(env, escenario["h"], **datos)
    assert r.status_code == 400 and texto in r.json()["detail"]


def test_crear_control_rechaza_motivo_corto_y_duplicado(env, escenario):
    base = {"paciente_id": escenario["paciente_doctor"].id, "fecha_programada": _d(5).isoformat()}
    assert _crear(env, escenario["h"], **base, motivo="ab").status_code == 422
    assert _crear(env, escenario["h"], **base, motivo="Control").status_code == 201
    r = _crear(env, escenario["h"], **base, motivo="Otro control")
    assert r.status_code == 400 and "ya tiene un control pendiente" in r.json()["detail"]


def test_crear_control_evaluacion_de_otro_paciente(env, escenario):
    with env.new_session() as db:
        eid = _evaluar(db, escenario["paciente_enfermera"].id, escenario["doctor"].id, hace=0, banda="bajo", indice=0.1)
        db.commit()
    r = _crear(env, escenario["h"], paciente_id=escenario["paciente_doctor"].id, evaluacion_id=eid,
               fecha_programada=_d(5).isoformat(), motivo="Control")
    assert r.status_code == 400 and "no pertenece" in r.json()["detail"]


def test_crear_control_para_paciente_inactivo(env, escenario):
    with env.new_session() as db:
        db.get(type(escenario["paciente_doctor"]), escenario["paciente_doctor"].id).activo = False
        db.commit()
    r = _crear(env, escenario["h"], paciente_id=escenario["paciente_doctor"].id, fecha_programada=_d(5).isoformat(),
               motivo="Control")
    assert r.status_code == 400 and "inactivo" in r.json()["detail"]


def test_crear_control_asociado_a_atencion(env, escenario):
    with env.new_session() as db:
        a = Atencion(paciente_id=escenario["paciente_doctor"].id, usuario_id=escenario["doctor"].id,
                     diagnostico="HTA", tratamiento="Losartán")
        db.add(a)
        db.commit()
        aid = a.id
    r = _crear(env, escenario["h"], paciente_id=escenario["paciente_doctor"].id, atencion_id=aid,
               fecha_programada=_d(7).isoformat(), motivo="Control post atención")
    assert r.status_code == 201 and r.json()["atencion_id"] == aid


# ── Cambios de estado ───────────────────────────────────────────────────
def _nuevo(env, b, dias=5):
    return _crear(env, b["h"], paciente_id=b["paciente_doctor"].id, fecha_programada=_d(dias).isoformat(),
                  motivo="Control").json()["id"]


def test_completar_control(env, escenario):
    cid = _nuevo(env, escenario)
    r = env.client.patch(f"/api/v1/seguimiento/controles/{cid}/completar", headers=escenario["h"],
                         json={"nota": " Presión controlada "})
    assert r.status_code == 200
    j = r.json()
    assert j["estado"] == "realizado" and j["fecha_realizada"] and j["nota_cierre"] == "Presión controlada"
    # Un control cerrado no se puede volver a cerrar
    r = env.client.patch(f"/api/v1/seguimiento/controles/{cid}/completar", headers=escenario["h"], json={})
    assert r.status_code == 409


def test_cancelar_control_exige_motivo(env, escenario):
    cid = _nuevo(env, escenario)
    url = f"/api/v1/seguimiento/controles/{cid}/cancelar"
    assert env.client.patch(url, headers=escenario["h"], json={}).status_code == 422
    r = env.client.patch(url, headers=escenario["h"], json={"motivo": "El paciente se mudó"})
    assert r.status_code == 200 and r.json()["estado"] == "cancelado"
    assert env.client.patch(f"/api/v1/seguimiento/controles/{cid}/reprogramar", headers=escenario["h"],
                            json={"fecha_programada": _d(9).isoformat()}).status_code == 409


def test_reprogramar_control(env, escenario):
    cid = _nuevo(env, escenario)
    url = f"/api/v1/seguimiento/controles/{cid}/reprogramar"
    r = env.client.patch(url, headers=escenario["h"], json={"fecha_programada": _d(12).isoformat(), "motivo": "Nuevo motivo"})
    assert r.status_code == 200 and r.json()["fecha_programada"] == _d(12).isoformat()
    assert r.json()["motivo"] == "Nuevo motivo"
    assert env.client.patch(url, headers=escenario["h"], json={"fecha_programada": _d(-2).isoformat()}).status_code == 400
    # No puede chocar con otro control pendiente del mismo paciente
    otro = _nuevo(env, escenario, dias=20)
    r = env.client.patch(f"/api/v1/seguimiento/controles/{otro}/reprogramar", headers=escenario["h"],
                         json={"fecha_programada": _d(12).isoformat()})
    assert r.status_code == 400


def test_control_inexistente_da_404(env, escenario):
    for accion, cuerpo in (("completar", {}), ("cancelar", {"motivo": "xxx"}),
                           ("reprogramar", {"fecha_programada": _d(3).isoformat()})):
        assert env.client.patch(f"/api/v1/seguimiento/controles/9999/{accion}", headers=escenario["h"],
                                json=cuerpo).status_code == 404


def test_listar_controles_filtra_y_pagina(env, escenario):
    r = _get(env, "/controles", escenario["h"], estado="pendiente")
    assert r.json()["total"] == 2
    r = _get(env, "/controles", escenario["h"], paciente_id=escenario["paciente_enfermera"].id)
    assert [c["vencido"] for c in r.json()["items"]] == [True]
    assert r.json()["items"][0]["dias_retraso"] == 5
    assert _get(env, "/controles", escenario["h"], estado="otro").status_code == 422
    assert len(_get(env, "/controles", escenario["h"], limit=1).json()["items"]) == 1


# ── Cola de prioridad ───────────────────────────────────────────────────
def test_cola_orden_y_resumen(env, escenario):
    _nuevo(env, escenario, dias=3)                          # Juan, esta semana, banda alta
    with env.new_session() as db:                           # Maria, próximo (20 días)
        _control(db, escenario["paciente_enfermera"].id, escenario["doctor"].id, fecha=_d(20), banda="moderado")
        db.commit()
    j = _get(env, "/cola", escenario["h"]).json()
    assert j["resumen"] == {"vencidos": 1, "hoy": 1, "semana": 1, "proximos": 1, "total": 4}
    assert [i["categoria"] for i in j["items"]] == ["vencido", "hoy", "semana", "proximo"]
    primero = j["items"][0]
    assert primero["dias"] == 5 and primero["banda"] == "moderado" and primero["indice"] == 54.0
    assert primero["motivo"] == "Control de presión" and primero["responsable"] == "Dr. Test"
    prios = [i["prioridad"] for i in j["items"]]
    assert prios == sorted(prios, reverse=True)


def test_cola_banda_alta_pasa_primero_entre_vencidos(env, escenario):
    with env.new_session() as db:                           # Juan (alto) vencido hace 2d vs Maria (moderado) hace 5d
        _control(db, escenario["paciente_doctor"].id, escenario["doctor"].id, fecha=_d(-2), banda="alto")
        db.commit()
    items = _get(env, "/cola", escenario["h"], categoria="vencido").json()["items"]
    assert [i["paciente_id"] for i in items][0] == escenario["paciente_doctor"].id


def test_cola_filtros(env, escenario):
    j = _get(env, "/cola", escenario["h"], categoria="hoy").json()
    assert j["total"] == 1 and j["resumen"]["total"] == 2           # el resumen no depende del filtro
    assert _get(env, "/cola", escenario["h"], q="33333333").json()["total"] == 1
    assert _get(env, "/cola", escenario["h"], q="zzzz").json()["total"] == 0
    assert _get(env, "/cola", escenario["h"], categoria="x").status_code == 422
    assert _get(env, "/cola", escenario["h"], limit=1, offset=1).json()["items"][0]["categoria"] == "hoy"


def test_cola_ignora_controles_cerrados(env, escenario):
    with env.new_session() as db:
        _control(db, escenario["paciente_doctor"].id, escenario["doctor"].id, fecha=_d(-3), estado="realizado",
                 realizado=datetime.now())
        _control(db, escenario["paciente_doctor"].id, escenario["doctor"].id, fecha=_d(-4), estado="cancelado")
        db.commit()
    assert _get(env, "/cola", escenario["h"]).json()["resumen"]["total"] == 2


# ── Brechas ─────────────────────────────────────────────────────────────
def test_brechas_banda_alta_sin_control(env, escenario):
    j = _get(env, "/brechas", escenario["h"]).json()
    assert j["total"] == 1                                  # Juan: alto y sin control; Legacy ya tiene control
    b = j["items"][0]
    assert b["paciente_id"] == escenario["paciente_doctor"].id and b["banda"] == "alto" and b["indice"] == 75.0
    assert b["dias_desde_evaluacion"] == 2 and b["plazo_sugerido_dias"] == 7 and b["distrito"] == "Cayma"
    # Al programarle un control deja de ser una brecha
    _nuevo(env, escenario)
    assert _get(env, "/brechas", escenario["h"]).json()["total"] == 0


def test_brechas_usa_solo_la_evaluacion_vigente(env, escenario):
    with env.new_session() as db:                           # Juan mejora a banda baja → ya no es brecha
        _evaluar(db, escenario["paciente_doctor"].id, escenario["doctor"].id, hace=0, banda="bajo", indice=0.1)
        db.commit()
    assert _get(env, "/brechas", escenario["h"]).json()["total"] == 0


def test_brechas_filtra_por_distrito_y_texto(env, escenario):
    assert _get(env, "/brechas", escenario["h"], q="no-existe").json()["total"] == 0
    with env.new_session() as db:
        distrito_id = db.query(Distrito).filter_by(nombre="Cayma").one().id
    assert _get(env, "/brechas", escenario["h"], distrito_id=distrito_id).json()["total"] == 1
    assert _get(env, "/brechas", escenario["h"], distrito_id=distrito_id + 50).json()["total"] == 0


# ── Deterioro ───────────────────────────────────────────────────────────
def test_deterioro_detecta_subida_de_banda(env, escenario):
    j = _get(env, "/deterioro", escenario["h"], dias=30).json()
    assert j["total"] == 1                                  # Maria 0.50→0.54 es estable; Legacy tiene 1 sola
    d = j["items"][0]
    assert d["paciente_id"] == escenario["paciente_doctor"].id and d["motivo"] == "Sube de banda"
    assert (d["banda_anterior"], d["banda_actual"]) == ("bajo", "alto")
    assert (d["indice_anterior"], d["indice_actual"], d["cambio"]) == (10.0, 75.0, 65.0)
    assert d["tiene_control_pendiente"] is False
    _nuevo(env, escenario)
    assert _get(env, "/deterioro", escenario["h"], dias=30).json()["items"][0]["tiene_control_pendiente"] is True


def test_deterioro_por_aumento_del_indice_sin_cambio_de_banda(env, escenario):
    with env.new_session() as db:                           # Maria: 0.54 → 0.66 = +12 puntos (sigue moderado)
        _evaluar(db, escenario["paciente_enfermera"].id, escenario["doctor"].id, hace=0, banda="moderado", indice=0.66)
        db.commit()
    items = _get(env, "/deterioro", escenario["h"], dias=30).json()["items"]
    maria = next(i for i in items if i["paciente_id"] == escenario["paciente_enfermera"].id)
    assert maria["motivo"] == "Aumento del índice" and maria["cambio"] == 12.0


def test_deterioro_respeta_el_periodo_y_valida(env, escenario):
    # Con 30 días entra el cambio de Juan (hace 2 días); un periodo distinto de los permitidos es 400
    assert _get(env, "/deterioro", escenario["h"], dias=30).json()["total"] == 1
    assert _get(env, "/deterioro", escenario["h"], dias=15).status_code == 400


def test_deterioro_ignora_mejorias(env, base):
    with env.new_session() as db:
        _evaluar(db, base["paciente_doctor"].id, base["doctor"].id, hace=10, banda="alto", indice=0.8)
        _evaluar(db, base["paciente_doctor"].id, base["doctor"].id, hace=1, banda="bajo", indice=0.1)
        db.commit()
    assert _get(env, "/deterioro", base["h"], dias=30).json()["total"] == 0


# ── Evolución ───────────────────────────────────────────────────────────
def test_evolucion_empeora(env, escenario):
    with env.new_session() as db:
        a = Atencion(paciente_id=escenario["paciente_doctor"].id, usuario_id=escenario["doctor"].id,
                     diagnostico="Hipertensión no controlada", tratamiento="Losartán")
        db.add(a)
        db.commit()
    _nuevo(env, escenario)
    j = _get(env, f"/pacientes/{escenario['paciente_doctor'].id}/evolucion", escenario["h"]).json()
    assert j["tendencia"] == "empeora" and "bajo → alto" in j["resumen_tendencia"]
    assert [p["indice"] for p in j["puntos"]] == [10.0, 75.0] and j["puntos"][1]["cambio"] == 65.0
    assert j["banda_actual"] == "alto" and j["indice_actual"] == 75.0 and j["proximo_control"] == _d(5).isoformat()
    tipos = {e["tipo"] for e in j["linea_tiempo"]}
    assert tipos == {"evaluacion", "atencion", "control"}
    fechas = [e["fecha"] for e in j["linea_tiempo"]]
    assert fechas == sorted(fechas, reverse=True)


def test_evolucion_estable_mejora_y_sin_datos(env, escenario):
    estable = _get(env, f"/pacientes/{escenario['paciente_enfermera'].id}/evolucion", escenario["h"]).json()
    assert estable["tendencia"] == "estable" and estable["linea_tiempo"][0]["tipo"] in ("evaluacion", "control")
    una = _get(env, f"/pacientes/{escenario['paciente_legacy'].id}/evolucion", escenario["h"]).json()
    assert una["tendencia"] == "sin_datos"
    with env.new_session() as db:
        _evaluar(db, escenario["paciente_doctor"].id, escenario["doctor"].id, hace=0, banda="bajo", indice=0.2)
        db.commit()
    mejora = _get(env, f"/pacientes/{escenario['paciente_doctor'].id}/evolucion", escenario["h"]).json()
    assert mejora["tendencia"] == "mejora" and "alto → bajo" in mejora["resumen_tendencia"]
    assert _get(env, "/pacientes/99999/evolucion", escenario["h"]).status_code == 404


def test_evolucion_sin_evaluaciones(env, base):
    j = _get(env, f"/pacientes/{base['paciente_doctor'].id}/evolucion", base["h"]).json()
    assert j["tendencia"] == "sin_datos" and j["puntos"] == [] and j["banda_actual"] is None


# ── Indicadores ─────────────────────────────────────────────────────────
def test_indicadores(env, escenario):
    d, m = escenario["doctor"].id, escenario["paciente_enfermera"].id
    with env.new_session() as db:
        _control(db, m, d, fecha=_d(-10), estado="realizado", realizado=datetime.combine(_d(-6), time(9)))  # 4 d tarde
        _control(db, m, d, fecha=_d(-8), estado="realizado", realizado=datetime.combine(_d(-8), time(9)))   # a tiempo
        _control(db, m, d, fecha=_d(-7), estado="cancelado")
        _control(db, m, d, fecha=_d(4), banda="moderado")                                                   # próximo
        db.commit()
    j = _get(env, "/indicadores", escenario["h"], dias=90).json()
    assert (j["pendientes"], j["vencidos"], j["para_hoy"], j["proximos_7_dias"]) == (3, 1, 1, 1)
    # exigibles: vencido(-5) + hoy + 2 realizados = 4 (el cancelado no cuenta); realizados = 2
    assert j["programados_en_periodo"] == 4 and j["realizados_en_periodo"] == 2
    assert j["cumplimiento"] == 50.0 and j["cancelados_en_periodo"] == 1
    assert j["atraso_promedio_dias"] == 4.0
    assert j["pacientes_alto_sin_control"] == 1 and j["deterioros_recientes"] == 1


def test_indicadores_sin_datos_y_periodo_invalido(env, base):
    j = _get(env, "/indicadores", base["h"], dias=30).json()
    assert j["pendientes"] == 0 and j["cumplimiento"] == 0.0 and j["atraso_promedio_dias"] == 0.0
    assert _get(env, "/indicadores", base["h"], dias=7).status_code == 400
