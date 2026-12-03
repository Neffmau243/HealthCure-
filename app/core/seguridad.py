"""
seguridad.py — AVISOS DE CONFIGURACIÓN INSEGURA AL ARRANCAR

No bloquea el arranque (en desarrollo es normal usar valores por defecto), pero deja
avisos claros en el log para que nadie despliegue con la configuración de ejemplo.
"""
import logging
from typing import List

from passlib.context import CryptContext

log = logging.getLogger("seguridad")
_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Contraseñas de las cuentas de demostración que crea el seed.
CUENTAS_DEMO = {
    "admin@healthcure.com": "admin123",
    "dr.garcia@healthcure.com": "doctor123",
    "ana.martinez@healthcure.com": "enfermera123",
}
SECRETOS_DE_EJEMPLO = ("CHANGE-THIS-IN-PRODUCTION-super-secret-key", "cambia-esta-clave-super-secreta-para-produccion")


def advertencias_seguridad(settings, db=None) -> List[str]:
    avisos: List[str] = []
    if settings.JWT_SECRET_KEY in SECRETOS_DE_EJEMPLO or len(settings.JWT_SECRET_KEY) < 32:
        avisos.append("JWT_SECRET_KEY es la de ejemplo o muy corta: cualquiera podría falsificar tokens. "
                      "Genera una con: python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
    if settings.cors_origins_list == ["*"]:
        avisos.append("CORS_ORIGINS=* acepta cualquier origen. En producción pon la URL real del frontend.")
    if getattr(settings, "REGISTRO_PUBLICO", False):
        avisos.append("REGISTRO_PUBLICO=true: cualquiera puede crear una cuenta con acceso clínico.")
    if db is not None:
        from app.models.usuario import Usuario
        for email, clave in CUENTAS_DEMO.items():
            u = db.query(Usuario).filter(Usuario.email == email, Usuario.activo.is_(True)).first()
            if u and _pwd.verify(clave, u.password_hash):
                avisos.append(f"La cuenta de demostración {email} sigue con su contraseña por defecto.")
    return avisos


def registrar_advertencias(settings, db=None) -> List[str]:
    avisos = advertencias_seguridad(settings, db)
    for a in avisos:
        log.warning("SEGURIDAD: %s", a)
    return avisos
