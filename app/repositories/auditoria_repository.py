"""
auditoria_repository.py — REPOSITORY: ACCESO A LA TABLA DE AUDITORÍA

Solo AGREGA y LEE. No hay métodos para actualizar ni borrar: la bitácora es
inmutable desde la aplicación.
"""
from datetime import date, datetime, time, timedelta
from typing import Iterator, Optional

from sqlalchemy import and_, case, func, or_
from sqlalchemy.orm import Session

from app.models.auditoria import Auditoria

MODULOS_CLINICOS = ("pacientes", "evaluaciones", "atenciones", "seguimiento")


def _inicio(d: date) -> datetime:
    return datetime.combine(d, time.min)


def _fin(d: date) -> datetime:
    """Límite superior EXCLUSIVO: el día siguiente a las 00:00 (usa el índice de fecha)."""
    return datetime.combine(d + timedelta(days=1), time.min)


class AuditoriaRepository:
    def __init__(self, db: Session):
        self.db = db

    # ── Escritura (solo agregar) ───────────────────────────────────────────
    def ultimo_hash(self, bloquear: bool = False) -> Optional[str]:
        """Hash del último registro. `bloquear` serializa escritores en MySQL (FOR UPDATE)."""
        consulta = self.db.query(Auditoria.hash).order_by(Auditoria.id.desc())
        if bloquear:
            consulta = consulta.with_for_update()
        fila = consulta.first()
        return fila[0] if fila else None

    def agregar(self, evento: Auditoria) -> Auditoria:
        self.db.add(evento)
        self.db.flush()
        return evento

    # ── Lectura ────────────────────────────────────────────────────────────
    def obtener(self, evento_id: int) -> Optional[Auditoria]:
        return self.db.get(Auditoria, evento_id)

    def _filtrada(self, desde, hasta, usuario_id, modulo, accion, exito, entidad, entidad_id, q):
        consulta = self.db.query(Auditoria)
        if desde:
            consulta = consulta.filter(Auditoria.fecha >= _inicio(desde))
        if hasta:
            consulta = consulta.filter(Auditoria.fecha < _fin(hasta))
        if usuario_id:
            consulta = consulta.filter(Auditoria.usuario_id == usuario_id)
        if modulo:
            consulta = consulta.filter(Auditoria.modulo == modulo)
        if accion:
            consulta = consulta.filter(Auditoria.accion == accion)
        if exito is not None:
            consulta = consulta.filter(Auditoria.exito.is_(exito))
        if entidad:
            consulta = consulta.filter(Auditoria.entidad == entidad)
        if entidad_id:
            consulta = consulta.filter(Auditoria.entidad_id == entidad_id)
        if q:
            patron = f"%{q.strip()}%"
            consulta = consulta.filter(or_(Auditoria.descripcion.like(patron), Auditoria.usuario.like(patron)))
        return consulta

    def listar(self, limit: int, offset: int, **filtros):
        consulta = self._filtrada(**filtros)
        total = consulta.count()
        filas = consulta.order_by(Auditoria.id.desc()).limit(limit).offset(offset).all()
        return total, filas

    def para_exportar(self, limite: int, **filtros) -> list[Auditoria]:
        return self._filtrada(**filtros).order_by(Auditoria.id.desc()).limit(limite).all()

    def recorrer(self, bloque: int = 500) -> Iterator[Auditoria]:
        """Todas las filas en orden de id, por bloques, para verificar la cadena."""
        ultimo = 0
        while True:
            filas = (
                self.db.query(Auditoria).filter(Auditoria.id > ultimo)
                .order_by(Auditoria.id).limit(bloque).all()
            )
            if not filas:
                return
            yield from filas
            ultimo = filas[-1].id

    def contar(self) -> int:
        return self.db.query(func.count(Auditoria.id)).scalar() or 0

    # ── Agregados para el resumen (todo en SQL) ────────────────────────────
    def _rango(self, desde: date, hasta: date):
        return (Auditoria.fecha >= _inicio(desde), Auditoria.fecha < _fin(hasta))

    def totales(self, desde: date, hasta: date) -> dict:
        r = self.db.query(
            func.count(Auditoria.id),
            func.count(func.distinct(Auditoria.usuario_id)),
            func.sum(case((Auditoria.accion == "login_fallido", 1), else_=0)),
            func.sum(case((Auditoria.exito.is_(False), 1), else_=0)),
            # Solo cuentan las acciones que SÍ se completaron (los rechazos van en su propio KPI)
            func.sum(case((and_(Auditoria.accion == "consultar", Auditoria.exito.is_(True),
                                Auditoria.modulo.in_(MODULOS_CLINICOS)), 1), else_=0)),
            func.sum(case((and_(Auditoria.accion.in_(("descargar", "exportar")), Auditoria.exito.is_(True)), 1), else_=0)),
            func.sum(case((and_(Auditoria.accion.in_(("crear", "editar", "activar", "desactivar")),
                                Auditoria.exito.is_(True)), 1), else_=0)),
        ).filter(*self._rango(desde, hasta)).one()
        return {
            "total": r[0] or 0, "usuarios": r[1] or 0, "login_fallidos": int(r[2] or 0),
            "rechazadas": int(r[3] or 0), "consultas": int(r[4] or 0), "descargas": int(r[5] or 0),
            "cambios": int(r[6] or 0),
        }

    def serie_diaria(self, desde: date, hasta: date):
        dia = func.date(Auditoria.fecha)
        return (
            self.db.query(dia, func.count(Auditoria.id),
                          func.sum(case((Auditoria.exito.is_(False), 1), else_=0)))
            .filter(*self._rango(desde, hasta)).group_by(dia).order_by(dia).all()
        )

    def conteo_por(self, columna, desde: date, hasta: date, limite: int = 10):
        return (
            self.db.query(columna, func.count(Auditoria.id).label("n"))
            .filter(*self._rango(desde, hasta), columna.isnot(None))
            .group_by(columna).order_by(func.count(Auditoria.id).desc(), columna).limit(limite).all()
        )
