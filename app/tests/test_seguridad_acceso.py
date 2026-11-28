"""Anti fuerza bruta, avisos de configuración insegura y correo inexistente."""
import pytest

from app.api.v1.auth import limite_login
from app.core.rate_limit import LimiteIntentos
from app.core.seguridad import advertencias_seguridad
from app.core.config import Settings


def _login(env, clave, email="doctor@test.com"):
    return env.client.post("/api/v1/auth/login", json={"email": email, "password": clave})


def test_se_bloquea_tras_demasiados_intentos_fallidos(env, usuarios_base):
    for _ in range(limite_login.max_intentos):
        assert _login(env, "mala").status_code == 401
    r = _login(env, "mala")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0
    assert "Demasiados intentos" in r.json()["detail"]
    # incluso con la clave correcta sigue bloqueado hasta que expire la ventana
    assert _login(env, "doctor123").status_code == 429


def test_login_correcto_reinicia_el_contador(env, usuarios_base):
    for _ in range(limite_login.max_intentos - 1):
        _login(env, "mala")
    assert _login(env, "doctor123").status_code == 200
    for _ in range(limite_login.max_intentos - 1):
        assert _login(env, "mala").status_code == 401  # empieza de cero


def test_el_bloqueo_es_por_correo_no_global(env, usuarios_base):
    for _ in range(limite_login.max_intentos):
        _login(env, "mala")
    assert _login(env, "mala").status_code == 429
    assert _login(env, "enfermera123", email="enfermera@test.com").status_code in (200, 401)  # otro correo no está bloqueado


def test_correo_inexistente_responde_igual_que_clave_mala(env, usuarios_base):
    a = _login(env, "mala")
    b = _login(env, "x" * 8, email="nadie@test.com")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_limitador_expira_y_no_crece_sin_limite():
    l = LimiteIntentos(max_intentos=2, ventana_segundos=0)  # ventana 0 → todo expira
    l.registrar_fallo("k"); l.registrar_fallo("k")
    assert l.segundos_de_espera("k") == 0
    l2 = LimiteIntentos(max_intentos=2, ventana_segundos=60)
    l2.registrar_fallo("a"); l2.registrar_fallo("a")
    assert l2.segundos_de_espera("a") > 0
    l2.limpiar("a")
    assert l2.segundos_de_espera("a") == 0


def test_avisos_de_configuracion_insegura():
    inseguro = Settings(JWT_SECRET_KEY="CHANGE-THIS-IN-PRODUCTION-super-secret-key", CORS_ORIGINS="*", REGISTRO_PUBLICO=True)
    avisos = " | ".join(advertencias_seguridad(inseguro))
    assert "JWT_SECRET_KEY" in avisos and "CORS_ORIGINS" in avisos and "REGISTRO_PUBLICO" in avisos
    seguro = Settings(JWT_SECRET_KEY="k" * 48, CORS_ORIGINS="https://app.ejemplo.pe", REGISTRO_PUBLICO=False)
    assert advertencias_seguridad(seguro) == []


def test_avisa_si_una_cuenta_demo_conserva_su_clave(env, usuarios_base):
    from app.core.seguridad import CUENTAS_DEMO
    email = next(iter(CUENTAS_DEMO))
    env.create_usuario("Demo", email, CUENTAS_DEMO[email], "admin")
    db = env.new_session()
    avisos = advertencias_seguridad(Settings(JWT_SECRET_KEY="k" * 48, CORS_ORIGINS="https://x.pe"), db)
    db.close()
    assert any(email in a for a in avisos)
