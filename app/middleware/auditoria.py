"""
auditoria.py — MIDDLEWARE DE AUDITORÍA (ASGI puro)

Registra, para cada petición a una ruta del catálogo, QUIÉN hizo QUÉ, SOBRE QUÉ
y CUÁNDO, sin tocar los routers existentes. Se ejecuta DESPUÉS de enviar la
respuesta, así que auditar nunca retrasa ni rompe una petición: si el registro
falla, se escribe un aviso en el log y la API sigue respondiendo normal.

Qué NO se guarda jamás: contraseñas, tokens, cuerpos de petición, documentos ni
datos personales de pacientes. Solo ids, método, ruta (con el documento
enmascarado), código HTTP, IP y navegador. Del login solo se guarda, en caso de
FALLO, el correo intentado (si tiene forma de correo) para detectar ataques.

Las rutas no incluidas en el catálogo (estáticos, /docs, /health, catálogos,
dashboard...) no se auditan para no llenar la bitácora de ruido.
"""
import json
import logging
import re
from typing import Optional

from starlette.concurrency import run_in_threadpool

from app.core.database import get_db
from app.models.usuario import Usuario
from app.services.auditoria_service import AuditoriaService
from app.services.auth_service import AuthService

log = logging.getLogger("auditoria")

PREFIJO = "/api/v1"
MAX_CUERPO = 65536

# (método, regex sobre la ruta sin prefijo, acción, módulo, entidad, descripción, de dónde sale el id)
# origen del id: "ruta" = grupo (?P<id>) de la URL · "respuesta" = campo id del JSON devuelto · None
CATALOGO = [
    ("POST", r"/auth/login", "login", "auth", "usuario", "Inicio de sesión", "respuesta_usuario"),
    ("POST", r"/auth/register", "crear", "auth", "usuario", "Registro de usuario", "respuesta"),
    # Pacientes
    ("GET", r"/pacientes/?", "consultar", "pacientes", None, "Listado de pacientes", None),
    ("GET", r"/pacientes/search", "consultar", "pacientes", None, "Búsqueda de pacientes", None),
    ("GET", r"/pacientes/by-documento/[^/]+", "consultar", "pacientes", "paciente",
     "Consulta de paciente por documento", "respuesta"),
    ("GET", r"/pacientes/(?P<id>\d+)", "consultar", "pacientes", "paciente", "Consulta de ficha de paciente", "ruta"),
    ("POST", r"/pacientes/?", "crear", "pacientes", "paciente", "Registro de paciente", "respuesta"),
    ("PUT", r"/pacientes/(?P<id>\d+)", "editar", "pacientes", "paciente", "Edición de paciente", "ruta"),
    # Evaluaciones
    ("POST", r"/evaluaciones/?", "crear", "evaluaciones", "evaluacion", "Nueva evaluación cardíaca", "respuesta"),
    ("GET", r"/evaluaciones/?", "consultar", "evaluaciones", None, "Listado de evaluaciones", None),
    ("GET", r"/evaluaciones/by-paciente/(?P<id>\d+)", "consultar", "evaluaciones", "paciente",
     "Historial de evaluaciones de un paciente", "ruta"),
    ("GET", r"/evaluaciones/(?P<id>\d+)/explicacion", "consultar", "evaluaciones", "evaluacion", "Explicación del índice del modelo", "ruta"),
    ("GET", r"/evaluaciones/(?P<id>\d+)/fua", "descargar", "evaluaciones", "evaluacion", "Descarga de FUA de evaluación", "ruta"),
    ("GET", r"/evaluaciones/(?P<id>\d+)", "consultar", "evaluaciones", "evaluacion", "Consulta de evaluación", "ruta"),
    # Atenciones
    ("POST", r"/atenciones/?", "crear", "atenciones", "atencion", "Nueva atención clínica", "respuesta"),
    ("GET", r"/atenciones/?", "consultar", "atenciones", None, "Listado de atenciones", None),
    ("GET", r"/atenciones/by-paciente/(?P<id>\d+)", "consultar", "atenciones", "paciente",
     "Historial de atenciones de un paciente", "ruta"),
    ("GET", r"/atenciones/(?P<id>\d+)/fua", "descargar", "atenciones", "atencion", "Descarga de FUA de atención", "ruta"),
    ("GET", r"/atenciones/(?P<id>\d+)", "consultar", "atenciones", "atencion", "Consulta de atención", "ruta"),
    # Administración
    ("GET", r"/admin/usuarios/?", "consultar", "administracion", "usuario", "Listado de usuarios", None),
    ("POST", r"/admin/usuarios/?", "crear", "administracion", "usuario", "Creación de usuario", "respuesta"),
    ("GET", r"/admin/usuarios/(?P<id>\d+)", "consultar", "administracion", "usuario", "Consulta de usuario", "ruta"),
    ("PUT", r"/admin/usuarios/(?P<id>\d+)", "editar", "administracion", "usuario", "Edición de usuario", "ruta"),
    ("PUT", r"/admin/usuarios/(?P<id>\d+)/activate", "activar", "administracion", "usuario", "Activación de usuario", "ruta"),
    ("PUT", r"/admin/usuarios/(?P<id>\d+)/deactivate", "desactivar", "administracion", "usuario", "Desactivación de usuario", "ruta"),
    ("POST", r"/admin/distritos/?", "crear", "administracion", "distrito", "Creación de distrito", "respuesta"),
    ("PUT", r"/admin/distritos/(?P<id>\d+)", "editar", "administracion", "distrito", "Edición de distrito", "ruta"),
    ("PUT", r"/admin/distritos/(?P<id>\d+)/deactivate", "desactivar", "administracion", "distrito", "Desactivación de distrito", "ruta"),
    ("POST", r"/admin/localidades/?", "crear", "administracion", "localidad", "Creación de localidad", "respuesta"),
    ("PUT", r"/admin/localidades/(?P<id>\d+)", "editar", "administracion", "localidad", "Edición de localidad", "ruta"),
    ("PUT", r"/admin/localidades/(?P<id>\d+)/deactivate", "desactivar", "administracion", "localidad", "Desactivación de localidad", "ruta"),
    # Reportes
    ("GET", r"/reportes/evaluaciones/export", "exportar", "reportes", None, "Exportación CSV de evaluaciones", None),
    # Seguimiento
    ("POST", r"/seguimiento/controles/?", "crear", "seguimiento", "control", "Programación de control", "respuesta"),
    ("PATCH", r"/seguimiento/controles/(?P<id>\d+)/completar", "editar", "seguimiento", "control", "Control marcado como realizado", "ruta"),
    ("PATCH", r"/seguimiento/controles/(?P<id>\d+)/cancelar", "editar", "seguimiento", "control", "Control cancelado", "ruta"),
    ("PATCH", r"/seguimiento/controles/(?P<id>\d+)/reprogramar", "editar", "seguimiento", "control", "Control reprogramado", "ruta"),
    ("GET", r"/seguimiento/pacientes/(?P<id>\d+)/evolucion", "consultar", "seguimiento", "paciente", "Evolución clínica de un paciente", "ruta"),
    # Auditoría (se audita a los auditores)
    ("GET", r"/auditoria/export", "exportar", "auditoria", None, "Exportación CSV de la bitácora", None),
    ("GET", r"/auditoria/verificar", "verificar", "auditoria", None, "Verificación de integridad de la bitácora", None),
]
_CATALOGO = [(m, re.compile(rf"^{r}$"), *resto) for m, r, *resto in CATALOGO]
_DOCUMENTO = re.compile(r"(/pacientes/by-documento/).+$")
_EMAIL = re.compile(r"^[^@\s]{1,100}@[^@\s]{1,100}$")


def buscar_ruta(metodo: str, ruta: str):
    """Devuelve (entrada, id_en_ruta) o None si la ruta no se audita."""
    if not ruta.startswith(PREFIJO):
        return None
    interna = ruta[len(PREFIJO):]
    for m, rx, accion, modulo, entidad, descripcion, origen in _CATALOGO:
        if m == metodo and (hit := rx.match(interna)):
            ident = hit.groupdict().get("id")
            return (accion, modulo, entidad, descripcion, origen), int(ident) if ident else None
    return None


def _json(cuerpo: bytes) -> dict:
    try:
        dato = json.loads(cuerpo)
        return dato if isinstance(dato, dict) else {}
    except (ValueError, UnicodeDecodeError):
        return {}


def _entero(valor) -> Optional[int]:
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else None


class AuditoriaMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] == "OPTIONS":
            return await self.app(scope, receive, send)
        coincide = buscar_ruta(scope["method"], scope["path"])
        if coincide is None:
            return await self.app(scope, receive, send)
        (accion, modulo, entidad, descripcion, origen), id_ruta = coincide
        es_login = accion == "login"

        # Login: se lee el cuerpo SOLO para el correo intentado y se reenvía intacto.
        cuerpo_peticion = b""
        if es_login:
            mensajes, mas = [], True
            while mas:
                msg = await receive()
                mensajes.append(msg)
                cuerpo_peticion += msg.get("body", b"") if len(cuerpo_peticion) < MAX_CUERPO else b""
                mas = msg.get("more_body", False) if msg["type"] == "http.request" else False
            pendientes = iter(mensajes)

            async def receive_reenviado():
                return next(pendientes, None) or await receive()
        else:
            receive_reenviado = receive

        estado = {"codigo": 500, "cuerpo": b""}
        quiere_cuerpo = origen in ("respuesta", "respuesta_usuario")

        async def send_espia(message):
            if message["type"] == "http.response.start":
                estado["codigo"] = message["status"]
            elif message["type"] == "http.response.body" and quiere_cuerpo and len(estado["cuerpo"]) < MAX_CUERPO:
                estado["cuerpo"] += message.get("body", b"")
            await send(message)

        try:
            await self.app(scope, receive_reenviado, send_espia)
        finally:
            try:
                await run_in_threadpool(
                    self._registrar, scope, estado, accion, modulo, entidad, descripcion, origen, id_ruta,
                    _json(cuerpo_peticion) if es_login else {},
                )
            except Exception:  # auditar jamás debe romper la API
                log.exception("No se pudo registrar el evento de auditoría")

    # ── Se ejecuta en un hilo, con su propia sesión ────────────────────────
    def _registrar(self, scope, estado, accion, modulo, entidad, descripcion, origen, id_ruta, cuerpo_login):
        codigo = estado["codigo"]
        ok = 200 <= codigo < 400
        respuesta = _json(estado["cuerpo"]) if (ok and estado["cuerpo"]) else {}
        ruta = _DOCUMENTO.sub(r"\1{documento}", scope["path"])  # nunca guardar el documento
        cabeceras = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        cliente = scope.get("client")

        # Misma sesión que usa la API (respeta el override de pruebas) con su commit/rollback.
        factoria = scope["app"].dependency_overrides.get(get_db, get_db)
        gen = factoria()
        db = next(gen)
        try:
            uid = nombre = rol = None
            entidad_id = id_ruta
            detalle = None
            if accion == "login":
                if ok:
                    u = respuesta.get("usuario") or {}
                    uid, nombre, rol = _entero(u.get("id")), u.get("nombre"), u.get("rol")
                    entidad_id = uid
                else:
                    accion = "login_fallido"
                    descripcion = "Intento de inicio de sesión rechazado"
                    correo = str(cuerpo_login.get("email", "")).strip()
                    detalle = f"correo intentado: {correo}" if _EMAIL.match(correo) else None
            else:
                uid, nombre, rol = self._usuario(db, cabeceras.get("authorization", ""))
                if origen == "respuesta" and ok:
                    entidad_id = _entero(respuesta.get("id"))
            if not ok and accion != "login_fallido":
                descripcion = f"{descripcion} (rechazado: HTTP {codigo})"

            AuditoriaService(db).registrar(
                accion=accion, modulo=modulo, entidad=entidad, entidad_id=entidad_id,
                descripcion=descripcion, metodo=scope["method"], ruta=ruta, codigo_estado=codigo,
                usuario_id=uid, usuario=nombre, rol=rol, detalle=detalle,
                ip=cliente[0] if cliente else None, user_agent=cabeceras.get("user-agent"),
            )
        except Exception as exc:
            try:
                gen.throw(exc)
            except StopIteration:
                pass
            except Exception:
                pass
            raise
        else:
            try:
                next(gen)  # commit + cierre, igual que get_db
            except StopIteration:
                pass

    @staticmethod
    def _usuario(db, autorizacion: str):
        esquema, _, token = autorizacion.partition(" ")
        if esquema.lower() != "bearer" or not token:
            return None, None, None
        payload = AuthService(db).decode_token(token)
        if not payload:
            return None, None, None
        try:
            uid = int(payload.get("sub"))
        except (TypeError, ValueError):
            return None, None, None
        u = db.get(Usuario, uid)
        return (uid, u.nombre, u.rol) if u else (uid, None, payload.get("rol"))
