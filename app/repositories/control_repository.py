"""
control_repository.py — REPOSITORY: CONSULTAS DEL MÓDULO DE SEGUIMIENTO

Única capa que habla con la base de datos para controles, cola de prioridad,
brechas de seguimiento y deterioro. Las reglas (plazos, prioridades, umbrales)
viven en SeguimientoService; aquí solo hay consultas.

"Evaluación vigente" de un paciente = su evaluación más reciente (mayor id).
El deterioro se detecta con la función de ventana LAG (MySQL 8+/MariaDB 10.2+,
SQLite 3.25+): compara cada evaluación con la inmediatamente anterior del mismo
paciente, sin traer todas las filas al servidor.
"""
from datetime import date, datetime, time, timedelta
from typing import Optional

from sqlalchemy import and_, case, exists, func, or_, select
from sqlalchemy.orm import Session, aliased, joinedload

from app.models.atencion import Atencion
from app.models.control import Control
from app.models.distrito import Distrito
from app.models.evaluacion import Evaluacion
from app.models.paciente import Paciente
from app.models.usuario import Usuario

_RANGO_BANDA = case(
    (Evaluacion.clasificacion == "alto", 3),
    (Evaluacion.clasificacion == "moderado", 2),
    else_=1,
)


def _busqueda(q: Optional[str]):
    if not q:
        return None
    patron = f"%{q.strip()}%"
    return or_(
        Paciente.documento_identidad.like(patron),
        Paciente.nombres.like(patron),
        Paciente.apellido_paterno.like(patron),
        Paciente.apellido_materno.like(patron),
    )


class ControlRepository:
    def __init__(self, db: Session):
        self.db = db

    # ── Subconsulta: id de la evaluación vigente por paciente ──────────────
    @staticmethod
    def _vigentes():
        return (
            select(func.max(Evaluacion.id).label("eid"))
            .group_by(Evaluacion.paciente_id)
            .subquery("vigentes")
        )

    # ── Lecturas simples ───────────────────────────────────────────────────
    def paciente(self, paciente_id: int) -> Optional[Paciente]:
        return self.db.get(Paciente, paciente_id)

    def evaluacion(self, evaluacion_id: int) -> Optional[Evaluacion]:
        return self.db.get(Evaluacion, evaluacion_id)

    def atencion(self, atencion_id: int) -> Optional[Atencion]:
        return self.db.get(Atencion, atencion_id)

    def usuario(self, usuario_id: int) -> Optional[Usuario]:
        return self.db.get(Usuario, usuario_id)

    def evaluacion_vigente(self, paciente_id: int) -> Optional[Evaluacion]:
        return (
            self.db.query(Evaluacion)
            .filter(Evaluacion.paciente_id == paciente_id)
            .order_by(Evaluacion.created_at.desc(), Evaluacion.id.desc())
            .first()
        )

    def pendiente_en(self, paciente_id: int, fecha: date) -> Optional[Control]:
        return (
            self.db.query(Control)
            .filter(Control.paciente_id == paciente_id, Control.estado == "pendiente",
                    Control.fecha_programada == fecha)
            .first()
        )

    def control(self, control_id: int) -> Optional[Control]:
        return (
            self.db.query(Control)
            .options(joinedload(Control.paciente), joinedload(Control.responsable), joinedload(Control.usuario))
            .filter(Control.id == control_id)
            .first()
        )

    # ── Escritura ──────────────────────────────────────────────────────────
    def crear(self, control: Control) -> Control:
        self.db.add(control)
        self.db.commit()
        return self.control(control.id)

    def guardar(self, control: Control) -> Control:
        self.db.commit()
        return self.control(control.id)

    # ── Listado de controles ───────────────────────────────────────────────
    def listar(self, estado: Optional[str], paciente_id: Optional[int], limit: int, offset: int):
        q = self.db.query(Control)
        if estado:
            q = q.filter(Control.estado == estado)
        if paciente_id:
            q = q.filter(Control.paciente_id == paciente_id)
        total = q.count()
        filas = (
            q.options(joinedload(Control.paciente), joinedload(Control.responsable), joinedload(Control.usuario))
            .order_by(Control.fecha_programada.desc(), Control.id.desc())
            .limit(limit).offset(offset).all()
        )
        return total, filas

    def controles_de(self, paciente_id: int) -> list[Control]:
        return (
            self.db.query(Control).filter(Control.paciente_id == paciente_id)
            .order_by(Control.fecha_programada, Control.id).all()
        )

    # ── Cola: controles pendientes con el contexto clínico del paciente ────
    def pendientes_con_contexto(self, distrito_id: Optional[int], q: Optional[str], responsable_id: Optional[int]):
        resp = aliased(Usuario)
        ultima = (
            select(func.max(Evaluacion.id)).where(Evaluacion.paciente_id == Paciente.id)
            .correlate(Paciente).scalar_subquery()
        )
        stmt = (
            select(Control, Paciente, Distrito.nombre, Evaluacion.clasificacion, Evaluacion.probabilidad, resp.nombre)
            .join(Paciente, Paciente.id == Control.paciente_id)
            .outerjoin(Distrito, Distrito.id == Paciente.distrito_id)
            .outerjoin(Evaluacion, Evaluacion.id == ultima)
            .outerjoin(resp, resp.id == Control.responsable_id)
            .where(Control.estado == "pendiente", Paciente.activo.is_(True))
        )
        if distrito_id:
            stmt = stmt.where(Paciente.distrito_id == distrito_id)
        if responsable_id:
            stmt = stmt.where(Control.responsable_id == responsable_id)
        cond = _busqueda(q)
        if cond is not None:
            stmt = stmt.where(cond)
        return self.db.execute(stmt).all()

    # ── Brechas: banda alta vigente y ningún control pendiente ─────────────
    def _stmt_brechas(self):
        vig = self._vigentes()
        hay_pendiente = exists().where(Control.paciente_id == Paciente.id, Control.estado == "pendiente")
        return (
            select(Paciente, Distrito.nombre, Evaluacion)
            .join(Evaluacion, Evaluacion.paciente_id == Paciente.id)
            .join(vig, vig.c.eid == Evaluacion.id)
            .outerjoin(Distrito, Distrito.id == Paciente.distrito_id)
            .where(Paciente.activo.is_(True), Evaluacion.clasificacion == "alto", ~hay_pendiente)
        )

    def brechas(self, distrito_id: Optional[int], q: Optional[str]):
        stmt = self._stmt_brechas()
        if distrito_id:
            stmt = stmt.where(Paciente.distrito_id == distrito_id)
        cond = _busqueda(q)
        if cond is not None:
            stmt = stmt.where(cond)
        return self.db.execute(stmt.order_by(Evaluacion.created_at.asc())).all()

    def contar_brechas(self) -> int:
        return self.db.execute(select(func.count()).select_from(self._stmt_brechas().subquery())).scalar_one()

    # ── Deterioro: compara cada evaluación con la anterior del paciente ────
    def deterioros(self, desde: date, umbral: float):
        """
        Evaluaciones desde `desde` que suben de banda o aumentan el índice en
        `umbral` puntos (escala 0-1) respecto a la evaluación previa del paciente.
        """
        orden = (Evaluacion.created_at, Evaluacion.id)
        previa_p = func.lag(Evaluacion.probabilidad).over(partition_by=Evaluacion.paciente_id, order_by=orden)
        previa_c = func.lag(Evaluacion.clasificacion).over(partition_by=Evaluacion.paciente_id, order_by=orden)
        sub = select(
            Evaluacion.id.label("id"), Evaluacion.paciente_id.label("paciente_id"),
            Evaluacion.created_at.label("created_at"), Evaluacion.probabilidad.label("p"),
            Evaluacion.clasificacion.label("c"), previa_p.label("p_ant"), previa_c.label("c_ant"),
        ).subquery("con_previa")

        def rango(col):
            return case((col == "alto", 3), (col == "moderado", 2), else_=1)

        stmt = (
            select(sub, Paciente, Distrito.nombre)
            .join(Paciente, Paciente.id == sub.c.paciente_id)
            .outerjoin(Distrito, Distrito.id == Paciente.distrito_id)
            .where(
                sub.c.created_at >= datetime.combine(desde, time.min),
                sub.c.p_ant.isnot(None),
                Paciente.activo.is_(True),
                or_(rango(sub.c.c) > rango(sub.c.c_ant), sub.c.p - sub.c.p_ant >= umbral),
            )
            .order_by(sub.c.created_at.desc(), sub.c.id.desc())
        )
        return self.db.execute(stmt).all()

    def pacientes_con_pendiente(self, ids: list[int]) -> set[int]:
        if not ids:
            return set()
        filas = self.db.execute(
            select(Control.paciente_id).where(Control.estado == "pendiente", Control.paciente_id.in_(ids)).distinct()
        ).all()
        return {f[0] for f in filas}

    # ── Historia del paciente ──────────────────────────────────────────────
    def evaluaciones_de(self, paciente_id: int) -> list[Evaluacion]:
        return (
            self.db.query(Evaluacion).filter(Evaluacion.paciente_id == paciente_id)
            .order_by(Evaluacion.created_at, Evaluacion.id).all()
        )

    def atenciones_de(self, paciente_id: int) -> list[Atencion]:
        return (
            self.db.query(Atencion).filter(Atencion.paciente_id == paciente_id)
            .order_by(Atencion.created_at, Atencion.id).all()
        )

    # ── Indicadores (agregados en SQL) ─────────────────────────────────────
    def conteo(self, *condiciones) -> int:
        return self.db.query(func.count(Control.id)).filter(*condiciones).scalar() or 0

    def realizados_en(self, desde: date, hasta: date):
        """(fecha_programada, fecha_realizada) de los controles realizados con fecha en el periodo."""
        return self.db.execute(
            select(Control.fecha_programada, Control.fecha_realizada)
            .where(Control.estado == "realizado", Control.fecha_programada >= desde,
                   Control.fecha_programada <= hasta)
        ).all()
