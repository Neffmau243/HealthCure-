"""
Tests de la explicabilidad del modelo (TreeSHAP exacto de XGBoost).

Se ejecuta el modelo REAL. Se comprueban las propiedades que hacen confiable la
explicación: la suma es exacta, el orden es por peso, las respuestas de riesgo
empujan hacia arriba, y los casos de borde (404, 401, modelo distinto, modelo no
XGBoost) responden con claridad.
"""
import math

import pytest

from app.ml import explicador
from app.ml.explicador import ExplicabilidadNoDisponible, direccion_esperada, explicar, texto_valor
from app.ml.predictor import predict
from app.services.explicabilidad_service import armar_resumen

RIESGO = dict(edad=67, presion_alta=1, colesterol_alto=1, tabaquismo=1, actividad_fisica=0, antecedente_acv=0,
              diabetes=1, salud_general=4, dificultad_para_caminar=1)
SANO = dict(edad=30, presion_alta=0, colesterol_alto=0, tabaquismo=0, actividad_fisica=1, antecedente_acv=0,
            diabetes=0, salud_general=1, dificultad_para_caminar=0)


# ── Propiedades matemáticas ────────────────────────────────────────────────
@pytest.mark.parametrize("caso", [RIESGO, SANO])
def test_indice_coincide_con_el_predictor(caso):
    assert explicar(caso)["indice_exacto"] == pytest.approx(predict(caso).probabilidad, abs=1e-5)


@pytest.mark.parametrize("caso", [RIESGO, SANO])
def test_puntos_suman_indice_menos_base(caso):
    e = explicar(caso)
    assert sum(f["puntos"] for f in e["factores"]) == pytest.approx(e["indice"] - e["base"], abs=0.1)


def test_hay_nueve_factores_ordenados_por_peso():
    e = explicar(RIESGO)
    assert len(e["factores"]) == 9 and {f["variable"] for f in e["factores"]} == set(explicador.FEATURE_COLUMNS)
    pesos = [abs(f["puntos"]) for f in e["factores"]]
    assert pesos == sorted(pesos, reverse=True)
    assert sum(f["peso_relativo"] for f in e["factores"]) == pytest.approx(100, abs=0.5)


def test_es_determinista():
    assert explicar(RIESGO) == explicar(RIESGO)


def test_logit_exacto_suma_el_indice():
    """Propiedad de TreeSHAP: sigmoide(sesgo + Σ contribuciones) == predict_proba."""
    from app.ml.preprocessor import preprocess
    contribs, sesgo = explicador._contribuciones(preprocess(RIESGO))
    assert 1 / (1 + math.exp(-(sesgo + sum(contribs)))) == pytest.approx(predict(RIESGO).probabilidad, abs=1e-5)


# ── Sentido de los efectos ─────────────────────────────────────────────────
def test_factores_de_riesgo_empujan_hacia_arriba():
    f = {x["variable"]: x for x in explicar(RIESGO)["factores"]}
    for v in ("presion_alta", "colesterol_alto", "tabaquismo", "diabetes", "dificultad_para_caminar", "salud_general"):
        assert f[v]["efecto"] == "sube" and f[v]["puntos"] > 0, v


def test_paciente_sano_tiene_indice_menor_a_la_base():
    e = explicar(SANO)
    assert e["indice"] < e["base"]
    assert sum(1 for f in e["factores"] if f["efecto"] == "baja") >= 4


def test_marca_efectos_contraintuitivos_sin_inventar_otros():
    """En este modelo «sin actividad física» baja el índice; la explicación debe avisarlo."""
    f = {x["variable"]: x for x in explicar(RIESGO)["factores"]}
    assert f["actividad_fisica"]["contraintuitivo"] is True
    assert f["presion_alta"]["contraintuitivo"] is False


def test_direccion_esperada():
    assert direccion_esperada("actividad_fisica", {"actividad_fisica": 0}) == "sube"
    assert direccion_esperada("actividad_fisica", {"actividad_fisica": 1}) == "baja"
    assert direccion_esperada("diabetes", {"diabetes": 1}) == "sube"
    assert direccion_esperada("salud_general", {"salud_general": 3}) is None
    assert direccion_esperada("edad", {"edad": 67}) == "sube"
    assert direccion_esperada("edad", {"edad": 52}) is None


def test_texto_valor():
    assert texto_valor("edad", RIESGO) == "67 años (grupo 65–69)"
    assert texto_valor("salud_general", RIESGO) == "Regular"
    assert texto_valor("tabaquismo", RIESGO) == "Sí" and texto_valor("diabetes", SANO) == "No"


def test_resumen_menciona_lo_principal_y_el_aviso():
    e = explicar(RIESGO)
    r = armar_resumen(e["indice"], e["base"], e["factores"])
    assert "Lo que más lo elevó" in r and "salud general percibida (regular)" in r
    assert "Ojo:" in r and "no una indicación médica" in r


# ── Endpoint ───────────────────────────────────────────────────────────────
def _evaluar(env, u, caso=RIESGO):
    cuerpo = {k: (bool(v) if k not in ("edad", "salud_general") else v) for k, v in caso.items()}
    r = env.client.post("/api/v1/evaluaciones/", headers=env.auth_header(u["doctor"].id, "usuario"),
                        json={"paciente_id": u["paciente_doctor"].id, **cuerpo})
    assert r.status_code == 201, r.text
    return r.json()


def test_endpoint_explica_una_evaluacion_guardada(env, usuarios_base):
    ev = _evaluar(env, usuarios_base)
    r = env.client.get(f"/api/v1/evaluaciones/{ev['id']}/explicacion", headers=env.auth_header(usuarios_base["doctor"].id, "usuario"))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["evaluacion_id"] == ev["id"] and d["coincide_con_guardado"] is True
    assert d["indice"] == pytest.approx(ev["probabilidad"] * 100, abs=0.01)
    assert len(d["factores"]) == 9 and "TreeSHAP" in d["metodo"] and d["advertencia"]
    assert d["modelo_version_guardada"] == d["modelo_version_actual"]


def test_endpoint_exige_token_y_existencia(env, usuarios_base):
    assert env.client.get("/api/v1/evaluaciones/1/explicacion").status_code == 401
    h = env.auth_header(usuarios_base["doctor"].id, "usuario")
    assert env.client.get("/api/v1/evaluaciones/99999/explicacion", headers=h).status_code == 404


def test_avisa_si_el_modelo_cambio_desde_que_se_guardo(env, usuarios_base):
    from sqlalchemy import text
    ev = _evaluar(env, usuarios_base)
    db = env.new_session()
    db.execute(text("UPDATE evaluaciones SET probabilidad = 0.123456 WHERE id = :i"), {"i": ev["id"]})
    db.commit(); db.close()
    d = env.client.get(f"/api/v1/evaluaciones/{ev['id']}/explicacion", headers=env.auth_header(usuarios_base["doctor"].id, "usuario")).json()
    assert d["coincide_con_guardado"] is False


def test_modelo_sin_soporte_responde_503(env, usuarios_base, monkeypatch):
    ev = _evaluar(env, usuarios_base)
    monkeypatch.setattr(explicador, "load_model", lambda: object())  # no es XGBoost
    r = env.client.get(f"/api/v1/evaluaciones/{ev['id']}/explicacion", headers=env.auth_header(usuarios_base["doctor"].id, "usuario"))
    assert r.status_code == 503 and "no permite explicar" in r.json()["detail"]


def test_la_consulta_de_explicacion_queda_auditada(env, usuarios_base):
    from app.models.auditoria import Auditoria
    ev = _evaluar(env, usuarios_base)
    env.client.get(f"/api/v1/evaluaciones/{ev['id']}/explicacion", headers=env.auth_header(usuarios_base["doctor"].id, "usuario"))
    db = env.new_session()
    e = db.query(Auditoria).filter(Auditoria.descripcion.like("Explicación%")).one()
    db.close()
    assert e.accion == "consultar" and e.entidad == "evaluacion" and e.entidad_id == ev["id"]


def test_explicar_con_datos_invalidos_falla_claro():
    with pytest.raises(ValueError):
        explicar({**RIESGO, "salud_general": 9})
