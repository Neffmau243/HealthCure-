"""
MATRIZ DE PERMISOS (separación de funciones admin ↔ personal de salud)

Es la fuente de verdad de «quién puede qué». Recorre TODA la API con tres identidades
(sin sesión, administrador, personal de salud) y comprueba el código HTTP:

  * Sin token                      → 401 en todo lo protegido.
  * Ruta de ADMIN                  → el personal de salud recibe 403.
  * Ruta CLÍNICA                   → el administrador recibe 403.
  * Ruta COMPARTIDA (agregados)    → ambos entran.

Si alguien agrega una ruta nueva sin declararla aquí, `test_la_matriz_cubre_toda_la_api`
falla: así ninguna ruta queda abierta a todos por olvido.
"""
import re

import pytest

import main

PUBLICAS = {("GET", "/health"), ("POST", "/api/v1/auth/login"), ("POST", "/api/v1/auth/register")}

# Cualquier usuario autenticado (datos no clínicos o agregados sin datos personales)
COMPARTIDAS = {
    ("GET", "/api/v1/auth/me"),
    ("GET", "/api/v1/catalogos/distritos"),
    ("GET", "/api/v1/catalogos/localidades"),
    ("GET", "/api/v1/reportes/dashboard"),
    ("GET", "/api/v1/evaluaciones/resumen"),
    ("GET", "/api/v1/seguimiento/indicadores"),
}

# Solo administrador
ADMIN = {
    (m, p) for p, ms in main.app.openapi()["paths"].items() for m in map(str.upper, ms)
    if p.startswith("/api/v1/admin/") or p.startswith("/api/v1/auditoria/")
} | {("GET", "/api/v1/reportes/evaluaciones/export")}


def _todas():
    return {(m.upper(), p) for p, ms in main.app.openapi()["paths"].items() for m in ms}


# Todo lo demás es clínico: solo personal de salud
CLINICAS = _todas() - PUBLICAS - COMPARTIDAS - ADMIN


def _url(ruta):
    return re.sub(r"\{[^}]+\}", "1", ruta)


def _llamar(env, metodo, ruta, headers):
    return env.client.request(metodo, _url(ruta), headers=headers, json={} if metodo in ("POST", "PUT", "PATCH") else None)


@pytest.fixture()
def quienes(env, usuarios_base):
    return {
        "admin": env.auth_header(usuarios_base["admin"].id, "admin"),
        "doctor": env.auth_header(usuarios_base["doctor"].id, "usuario"),
    }


def test_la_matriz_cubre_toda_la_api():
    assert not (PUBLICAS | COMPARTIDAS) - _todas(), "la matriz menciona rutas que ya no existen"
    assert len(CLINICAS) >= 25 and len(ADMIN) >= 19
    # las clínicas incluyen lo esperado
    for esperado in [("POST", "/api/v1/pacientes/"), ("PUT", "/api/v1/pacientes/{paciente_id}"),
                     ("POST", "/api/v1/evaluaciones/"), ("POST", "/api/v1/atenciones/"),
                     ("POST", "/api/v1/seguimiento/controles"), ("POST", "/api/v1/clinica/revisar"),
                     ("GET", "/api/v1/evaluaciones/{evaluacion_id}/explicacion"),
                     ("GET", "/api/v1/reportes/evaluaciones")]:
        assert esperado in CLINICAS, esperado


@pytest.mark.parametrize("metodo,ruta", sorted(CLINICAS | ADMIN | COMPARTIDAS))
def test_sin_sesion_siempre_401(env, metodo, ruta):
    assert _llamar(env, metodo, ruta, None).status_code == 401


@pytest.mark.parametrize("metodo,ruta", sorted(CLINICAS))
def test_el_admin_no_puede_hacer_acciones_clinicas(env, quienes, metodo, ruta):
    r = _llamar(env, metodo, ruta, quienes["admin"])
    assert r.status_code == 403, f"{metodo} {ruta} → {r.status_code}"
    assert "personal de salud" in r.json()["detail"]


@pytest.mark.parametrize("metodo,ruta", sorted(CLINICAS))
def test_el_personal_de_salud_si_entra_a_lo_clinico(env, quienes, metodo, ruta):
    assert _llamar(env, metodo, ruta, quienes["doctor"]).status_code not in (401, 403), f"{metodo} {ruta}"


@pytest.mark.parametrize("metodo,ruta", sorted(ADMIN))
def test_el_personal_de_salud_no_puede_hacer_acciones_de_admin(env, quienes, metodo, ruta):
    r = _llamar(env, metodo, ruta, quienes["doctor"])
    assert r.status_code == 403, f"{metodo} {ruta} → {r.status_code}"
    assert "administrador" in r.json()["detail"]


@pytest.mark.parametrize("metodo,ruta", sorted(ADMIN))
def test_el_admin_si_entra_a_lo_administrativo(env, quienes, metodo, ruta):
    assert _llamar(env, metodo, ruta, quienes["admin"]).status_code not in (401, 403), f"{metodo} {ruta}"


@pytest.mark.parametrize("metodo,ruta", sorted(COMPARTIDAS))
def test_las_rutas_compartidas_admiten_ambos_roles(env, quienes, metodo, ruta):
    for quien in ("admin", "doctor"):
        assert _llamar(env, metodo, ruta, quienes[quien]).status_code not in (401, 403), f"{quien} {metodo} {ruta}"


def test_un_usuario_desactivado_pierde_el_acceso_al_instante(env, usuarios_base):
    """El rol y el estado se leen de la base en cada petición, no del token."""
    h = env.auth_header(usuarios_base["doctor"].id, "usuario")
    assert env.client.get("/api/v1/auth/me", headers=h).status_code == 200
    admin_h = env.auth_header(usuarios_base["admin"].id, "admin")
    assert env.client.put(f"/api/v1/admin/usuarios/{usuarios_base['doctor'].id}/deactivate", headers=admin_h).status_code == 200
    assert env.client.get("/api/v1/auth/me", headers=h).status_code == 401


def test_el_rol_del_token_no_sirve_si_la_base_dice_otra_cosa(env, usuarios_base):
    """Un token que dice «admin» pero de un usuario que en la base es «usuario» NO obtiene permisos de admin."""
    h = env.auth_header(usuarios_base["doctor"].id, "admin")  # rol falsificado en el token
    assert env.client.get("/api/v1/admin/usuarios", headers=h).status_code == 403
