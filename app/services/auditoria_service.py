"""
auditoria_service.py — SERVICE: BITÁCORA DE AUDITORÍA CON CADENA DE HASHES

¿Cómo detecta manipulaciones?
  Cada registro guarda `hash` = SHA-256( hash del registro anterior + sus propios
  datos ). Si alguien edita o borra una fila directamente en la base, su hash (o
  el encadenado de la siguiente) deja de coincidir y `verificar()` lo reporta.

Reglas de privacidad:
  * Nunca se guardan contraseñas, tokens, cuerpos de petición ni datos personales
    de pacientes: solo identificadores (entidad + entidad_id).
  * Nombre y rol del usuario se copian en el registro (sin FK), para que el
    historial siga siendo legible aunque luego se edite o desactive al usuario.

Límite conocido: la cadena se serializa con un candado en memoria (un proceso) y
con SELECT ... FOR UPDATE en MySQL; suficiente para este despliegue.
"""
import csv
import hashlib
import io
import json
import threading
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.models.auditoria import ACCIONES, Auditoria
_A = Auditoria
from app.repositories.auditoria_repository import AuditoriaRepository

PERIODOS_PERMITIDOS = (7, 30, 90)
LIMITE_EXPORTACION = 5000
_CANDADO = threading.Lock()


def _cortar(texto, largo: int):
    if texto is None:
        return None
    texto = str(texto)
    return texto if len(texto) <= largo else texto[: largo - 1] + "…"


def calcular_hash(hash_previo: Optional[str], e: Auditoria) -> str:
    """Hash canónico del registro (JSON sin ambigüedad de separadores)."""
    campos = [
        hash_previo or "",
        e.fecha.replace(microsecond=0).isoformat(),
        e.usuario_id, e.usuario, e.rol, e.accion, e.modulo, e.entidad, e.entidad_id,
        e.descripcion, e.metodo, e.ruta, e.codigo_estado, 1 if e.exito else 0, e.ip, e.detalle,
    ]
    crudo = json.dumps(campos, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(crudo.encode("utf-8")).hexdigest()


def _neutralizar(valor) -> str:
    """Evita inyección de fórmulas al abrir el CSV en Excel."""
    texto = "" if valor is None else str(valor)
    return "'" + texto if texto[:1] in ("=", "+", "-", "@", "\t", "\r") else texto


class AuditoriaService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = AuditoriaRepository(db)

    # ── Escritura ──────────────────────────────────────────────────────────
    def registrar(
        self, *, accion: str, modulo: str, descripcion: str, metodo: str, ruta: str,
        codigo_estado: int, usuario_id: Optional[int] = None, usuario: Optional[str] = None,
        rol: Optional[str] = None, entidad: Optional[str] = None, entidad_id: Optional[int] = None,
        ip: Optional[str] = None, user_agent: Optional[str] = None, detalle: Optional[str] = None,
        fecha: Optional[datetime] = None,
    ) -> Auditoria:
        if accion not in ACCIONES:
            raise ValueError(f"Acción de auditoría no válida: {accion}")
        evento = Auditoria(
            fecha=(fecha or datetime.now()).replace(microsecond=0),
            usuario_id=usuario_id, usuario=_cortar(usuario, 150), rol=_cortar(rol, 20),
            accion=accion, modulo=_cortar(modulo, 30), entidad=_cortar(entidad, 30), entidad_id=entidad_id,
            descripcion=_cortar(descripcion, 255), metodo=_cortar(metodo, 10), ruta=_cortar(ruta, 255),
            codigo_estado=codigo_estado, exito=200 <= codigo_estado < 400,
            ip=_cortar(ip, 45), user_agent=_cortar(user_agent, 255), detalle=_cortar(detalle, 2000),
        )
        with _CANDADO:
            previo = self.repo.ultimo_hash(bloquear=True)
            evento.hash_previo = previo
            evento.hash = calcular_hash(previo, evento)
            self.repo.agregar(evento)
        return evento

    # ── Lectura ────────────────────────────────────────────────────────────
    def _validar(self, desde, hasta, accion, modulo):
        if desde and hasta and desde > hasta:
            raise ValueError("La fecha 'desde' no puede ser posterior a 'hasta'")
        if accion and accion not in ACCIONES:
            raise ValueError("Acción no válida")

    def listar(self, limit=25, offset=0, **filtros):
        self._validar(filtros.get("desde"), filtros.get("hasta"), filtros.get("accion"), filtros.get("modulo"))
        total, filas = self.repo.listar(limit, offset, **filtros)
        return {"total": total, "limit": limit, "offset": offset, "items": filas}

    def obtener(self, evento_id: int) -> Optional[Auditoria]:
        return self.repo.obtener(evento_id)

    def resumen(self, dias: int = 30) -> dict:
        if dias not in PERIODOS_PERMITIDOS:
            raise ValueError(f"Periodo no válido. Usa: {', '.join(map(str, PERIODOS_PERMITIDOS))}")
        hasta = date.today()
        desde = hasta - timedelta(days=dias - 1)
        t = self.repo.totales(desde, hasta)
        por_dia = {str(f[0]): (int(f[1]), int(f[2] or 0)) for f in self.repo.serie_diaria(desde, hasta)}
        serie = []
        for i in range(dias):  # días sin actividad aparecen en 0
            d = desde + timedelta(days=i)
            total, fallidos = por_dia.get(d.isoformat(), (0, 0))
            serie.append({"fecha": d, "total": total, "fallidos": fallidos})
        conteo = lambda col: [{"clave": c, "total": n} for c, n in self.repo.conteo_por(col, desde, hasta)]
        return {
            "periodo_dias": dias, "desde": desde, "hasta": hasta,
            "total_eventos": t["total"], "usuarios_activos": t["usuarios"],
            "accesos_fallidos": t["login_fallidos"], "acciones_rechazadas": t["rechazadas"],
            "consultas_clinicas": t["consultas"], "descargas_exportaciones": t["descargas"],
            "cambios_de_datos": t["cambios"], "serie_diaria": serie,
            "por_modulo": conteo(_A.modulo), "por_accion": conteo(_A.accion), "por_usuario": conteo(_A.usuario),
        }

    def verificar(self) -> dict:
        """Recorre toda la cadena y reporta la primera inconsistencia."""
        previo, verificados = None, 0
        total = self.repo.contar()
        for e in self.repo.recorrer():
            if e.hash_previo != previo:
                return self._resultado(False, verificados, total, e.id,
                                       f"El registro #{e.id} no enlaza con el anterior: posible borrado o inserción.")
            if calcular_hash(previo, e) != e.hash:
                return self._resultado(False, verificados, total, e.id,
                                       f"El registro #{e.id} fue modificado después de guardarse.")
            previo = e.hash
            verificados += 1
        return self._resultado(True, verificados, total, None,
                               f"Cadena íntegra: {verificados} registros verificados.")

    @staticmethod
    def _resultado(valido, verificados, total, primer_error, mensaje) -> dict:
        return {"valido": valido, "verificados": verificados, "total": total,
                "primer_error_id": primer_error, "mensaje": mensaje}

    def exportar_csv(self, **filtros) -> str:
        self._validar(filtros.get("desde"), filtros.get("hasta"), filtros.get("accion"), filtros.get("modulo"))
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\r\n")
        w.writerow(["id", "fecha", "usuario_id", "usuario", "rol", "accion", "modulo", "entidad",
                    "entidad_id", "descripcion", "metodo", "ruta", "codigo_estado", "exito", "ip", "hash"])
        for e in self.repo.para_exportar(LIMITE_EXPORTACION, **filtros):
            w.writerow([e.id, e.fecha.isoformat(sep=" "), e.usuario_id, _neutralizar(e.usuario), e.rol,
                        e.accion, e.modulo, e.entidad, e.entidad_id, _neutralizar(e.descripcion),
                        e.metodo, _neutralizar(e.ruta), e.codigo_estado, "si" if e.exito else "no",
                        e.ip, e.hash])
        return buf.getvalue()
