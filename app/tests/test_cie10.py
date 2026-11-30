"""
test_cie10.py — CATÁLOGO CIE-10 Y SU REGISTRO EN LA ATENCIÓN

Cubre:
  - Parseo de la respuesta de la NLM (sin red: se usa una respuesta fija).
  - Validación del término de búsqueda.
  - Endpoint GET /api/v1/catalogos/cie10: auth, 422, 200 y 503.
  - El código viaja del request al registro y a los datos del FUA.

Los tests NO salen a internet: el servicio se reemplaza con monkeypatch.
"""
from datetime import date, datetime
from io import BytesIO

import pytest
from pypdf import PdfReader

from app.models.atencion import Atencion
from app.models.paciente import Paciente
from app.models.usuario import Usuario
from app.schemas.cie10 import CodigoCie10
from app.services import cie10_service
from app.services.fua_atencion import datos_fua_desde_atencion


@pytest.fixture(autouse=True)
def limpiar_cache():
    """El caché LRU vive en el módulo: se limpia entre tests."""
    cie10_service._buscar_cacheado.cache_clear()
    yield
    cie10_service._buscar_cacheado.cache_clear()

# Respuesta real del servicio para terms=diabetes&maxList=2
CRUDO_NLM = [
    94,
    ["E11.65", "E11.9"],
    None,
    [
        ["E11.65", "Type 2 diabetes mellitus with hyperglycemia"],
        ["E11.9", "Type 2 diabetes mellitus without complications"],
    ],
]


# ---------------------------------------------------------------
# Parseo de la respuesta externa
# ---------------------------------------------------------------

def test_parsear_respuesta_de_la_nlm():
    codigos = cie10_service._parsear(CRUDO_NLM, 10)
    assert [c.codigo for c in codigos] == ["E11.65", "E11.9"]
    assert codigos[0].descripcion == "Type 2 diabetes mellitus with hyperglycemia"


def test_parsear_respeta_el_limite():
    assert len(cie10_service._parsear(CRUDO_NLM, 1)) == 1


@pytest.mark.parametrize("crudo", [[], [0, [], None, []], {"detail": "error"}, None, [1, 2]])
def test_parsear_tolera_respuestas_vacias_o_malformadas(crudo):
    assert cie10_service._parsear(crudo, 10) == []


def test_buscar_exige_al_menos_tres_caracteres():
    with pytest.raises(ValueError):
        cie10_service.buscar_cie10("di")


# ---------------------------------------------------------------
# Búsqueda en español (traducción del término, no del código)
# ---------------------------------------------------------------

@pytest.mark.parametrize("espanol, ingles", [
    ("hipertensión", "hypertension"),
    ("hipertension", "hypertension"),
    ("hipertensión arterial", "essential hypertension"),
    ("diabetes tipo 2", "type 2 diabetes mellitus"),
    ("insuficiencia cardíaca", "heart failure"),
    ("dolor de pecho", "chest pain"),
    ("colesterol alto", "hypercholesterolemia"),
    ("dislipidemia", "dyslipidemia"),
    ("TABAQUISMO", "tobacco use"),
])
def test_traduce_terminos_clinicos_al_ingles(espanol, ingles):
    assert cie10_service._traducir(espanol) == ingles


def test_deja_pasar_terminos_que_no_conoce():
    assert cie10_service._traducir("xyzabc") == "xyzabc"


def test_descarta_palabras_sin_aporte():
    assert cie10_service._traducir("control de la hipertensión") == "control hypertension"


def test_busca_con_el_termino_traducido(monkeypatch):
    consultas = []

    def falso(termino, limite):
        consultas.append(termino)
        return [CodigoCie10(codigo="I10", descripcion="Essential (primary) hypertension")]

    monkeypatch.setattr(cie10_service, "_consultar", falso)

    resultados = cie10_service.buscar_cie10("hipertensión")

    assert [c.codigo for c in resultados] == ["I10"]
    assert consultas == ["hypertension"]


def test_reintenta_con_el_termino_original_si_la_traduccion_no_encuentra(monkeypatch):
    consultas = []

    def falso(termino, limite):
        consultas.append(termino)
        if termino == "hypertension maligna":
            return []
        return [CodigoCie10(codigo="I10", descripcion="Essential hypertension")]

    monkeypatch.setattr(cie10_service, "_consultar", falso)

    resultados = cie10_service.buscar_cie10("hipertensión maligna")

    assert consultas == ["hypertension maligna", "hipertensión maligna"]
    assert [c.codigo for c in resultados] == ["I10"]


# ---------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------

def test_catalogo_cie10_requiere_token(env):
    assert env.client.get("/api/v1/catalogos/cie10", params={"q": "diabetes"}).status_code == 401


def test_catalogo_cie10_valida_termino_corto(env, usuarios_base):
    headers = env.auth_header(usuarios_base["doctor"].id, "usuario")
    resp = env.client.get("/api/v1/catalogos/cie10", params={"q": "di"}, headers=headers)
    assert resp.status_code == 422, resp.text


def test_catalogo_cie10_devuelve_codigos(env, usuarios_base, monkeypatch):
    monkeypatch.setattr(
        cie10_service,
        "buscar_cie10",
        lambda termino, limite: [CodigoCie10(codigo="I10", descripcion="Essential hypertension")],
    )
    headers = env.auth_header(usuarios_base["doctor"].id, "usuario")

    resp = env.client.get("/api/v1/catalogos/cie10", params={"q": "hipertension"}, headers=headers)

    assert resp.status_code == 200, resp.text
    assert resp.json() == [{"codigo": "I10", "descripcion": "Essential hypertension"}]


def test_catalogo_cie10_responde_503_si_el_servicio_no_esta_disponible(env, usuarios_base, monkeypatch):
    def sin_catalogo(termino, limite):
        raise cie10_service.Cie10NoDisponible("sin conexión")

    monkeypatch.setattr(cie10_service, "buscar_cie10", sin_catalogo)
    headers = env.auth_header(usuarios_base["doctor"].id, "usuario")

    resp = env.client.get("/api/v1/catalogos/cie10", params={"q": "hipertension"}, headers=headers)

    assert resp.status_code == 503, resp.text
    assert resp.json()["detail"] == "sin conexión"


# ---------------------------------------------------------------
# El código en la atención y en el FUA
# ---------------------------------------------------------------

def test_atencion_guarda_y_normaliza_el_cie10(env, usuarios_base):
    headers = env.auth_header(usuarios_base["doctor"].id, "usuario")
    resp = env.client.post(
        "/api/v1/atenciones/",
        headers=headers,
        json={
            "paciente_id": usuarios_base["paciente_doctor"].id,
            "diagnostico": "Hipertensión arterial esencial",
            "tratamiento": "Losartán 50 mg cada 12 h por 30 días",
            "cie10": "i10",
        },
    )

    assert resp.status_code == 201, resp.text
    assert resp.json()["cie10"] == "I10"


def test_atencion_rechaza_cie10_con_formato_invalido(env, usuarios_base):
    headers = env.auth_header(usuarios_base["doctor"].id, "usuario")
    resp = env.client.post(
        "/api/v1/atenciones/",
        headers=headers,
        json={
            "paciente_id": usuarios_base["paciente_doctor"].id,
            "diagnostico": "Hipertensión arterial esencial",
            "tratamiento": "Losartán",
            "cie10": "no-es-un-codigo",
        },
    )

    assert resp.status_code == 422, resp.text


def test_atencion_sin_cie10_sigue_funcionando(env, usuarios_base):
    """Las atenciones sin código (y las antiguas) no deben romperse."""
    headers = env.auth_header(usuarios_base["doctor"].id, "usuario")
    resp = env.client.post(
        "/api/v1/atenciones/",
        headers=headers,
        json={
            "paciente_id": usuarios_base["paciente_doctor"].id,
            "diagnostico": "Control de rutina",
            "tratamiento": "Sin cambios",
        },
    )

    assert resp.status_code == 201, resp.text
    assert resp.json()["cie10"] is None


def test_datos_fua_llevan_el_cie10_en_la_primera_fila():
    atencion = Atencion(
        id=7,
        diagnostico="Hipertensión arterial esencial",
        tratamiento="Losartán 50 mg",
        cie10="I10",
        created_at=datetime(2026, 11, 27, 9, 0),
    )
    atencion.paciente = Paciente(
        tipo_documento="DNI",
        documento_identidad="12345678",
        apellido_paterno="Pérez",
        apellido_materno="Ruiz",
        nombres="Ana",
        sexo="F",
        tipo_seguro="SIS",
        fecha_nacimiento=date(1980, 1, 1),
    )
    atencion.usuario = Usuario(
        nombre="Dra. Prueba", email="prueba@test.com", password_hash="x", rol="usuario"
    )

    datos = datos_fua_desde_atencion(atencion)

    assert datos.diagnosticos[0] == ("Hipertensión arterial esencial", "I10")


def test_fua_de_la_atencion_es_una_pagina_y_trae_el_cie10(env, usuarios_base):
    """El PDF descargable: solo el formulario oficial, con el código impreso."""
    headers = env.auth_header(usuarios_base["doctor"].id, "usuario")
    creada = env.client.post(
        "/api/v1/atenciones/",
        headers=headers,
        json={
            "paciente_id": usuarios_base["paciente_doctor"].id,
            "diagnostico": "Hipertensión arterial esencial",
            "tratamiento": "Losartán 50 mg",
            "cie10": "I10",
        },
    ).json()

    resp = env.client.get(f"/api/v1/atenciones/{creada['id']}/fua", headers=headers)

    assert resp.status_code == 200, resp.text
    paginas = PdfReader(BytesIO(resp.content)).pages
    assert len(paginas) == 1
    assert "I10" in paginas[0].extract_text()
    assert "Hipertensión arterial esencial" in paginas[0].extract_text()
    assert "Banda del modelo:" not in paginas[0].extract_text()


def test_fua_de_la_atencion_puede_incluir_el_anexo(env, usuarios_base):
    headers = env.auth_header(usuarios_base["doctor"].id, "usuario")
    creada = env.client.post(
        "/api/v1/atenciones/",
        headers=headers,
        json={
            "paciente_id": usuarios_base["paciente_doctor"].id,
            "diagnostico": "Hipertensión arterial esencial",
            "tratamiento": "Losartán 50 mg",
            "cie10": "I10",
        },
    ).json()

    resp = env.client.get(
        f"/api/v1/atenciones/{creada['id']}/fua?incluir_anexo=true", headers=headers
    )

    assert resp.status_code == 200, resp.text
    paginas = PdfReader(BytesIO(resp.content)).pages
    # Formulario oficial + hoja clínica: dos páginas, no tres.
    assert len(paginas) == 2
    anexo = paginas[1].extract_text()
    assert "CIE-10: I10" in anexo
    assert "Losartán 50 mg" in anexo


def test_datos_fua_sin_cie10_deja_la_casilla_vacia():
    atencion = Atencion(
        id=8, diagnostico="Control de rutina", tratamiento="Sin cambios",
        created_at=datetime(2026, 11, 27, 9, 0),
    )
    atencion.paciente = Paciente(
        tipo_documento="DNI", documento_identidad="12345678",
        apellido_paterno="Pérez", apellido_materno="Ruiz", nombres="Ana",
        sexo="F", tipo_seguro="SIS", fecha_nacimiento=date(1980, 1, 1),
    )
    atencion.usuario = Usuario(
        nombre="Dra. Prueba", email="prueba@test.com", password_hash="x", rol="usuario"
    )

    datos = datos_fua_desde_atencion(atencion)

    assert datos.diagnosticos[0] == ("Control de rutina", "")
