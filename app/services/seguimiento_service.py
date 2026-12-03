"""
seguimiento_service.py — SERVICE: SEGUIMIENTO Y CONTINUIDAD DEL CUIDADO

Reglas de negocio del módulo (los endpoints solo traducen HTTP):

  1. PLAZO SUGERIDO según la banda del modelo: alto 7 días, moderado 30, bajo 90.
     El profesional puede cambiarlo; el sistema solo propone.
  2. COLA DE PRIORIDAD: controles pendientes ordenados por urgencia
     (vencido > hoy > esta semana > próximo) y, a igual categoría, por banda.
  3. BRECHAS: pacientes cuya última evaluación es de banda alta y no tienen
     ningún control pendiente (nadie les dio seguimiento).
  4. DETERIORO: una evaluación que sube de banda o aumenta el índice en
     10 puntos o más respecto a la anterior del mismo paciente.
  5. EVOLUCIÓN: serie de evaluaciones + línea de tiempo (evaluaciones,
     atenciones y controles) con la tendencia entre las dos últimas mediciones.
  6. INDICADORES: cumplimiento, atrasos y pendientes.

El índice se expone en escala 0-100. Es una puntuación del modelo que ordena el
riesgo; no es la probabilidad de tener una enfermedad.
"""
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.core.clinica import calcular_edad
from app.models.control import Control
from app.repositories.control_repository import ControlRepository
from app.schemas.seguimiento import (
    ColaSeguimiento, ControlCancelar, ControlCompletar, ControlCreate, ControlReprogramar,
    ControlResponse, EventoLinea, EvolucionPaciente, IndicadoresSeguimiento, ItemBrecha, ItemCola,
    ItemDeterioro, PaginaBrechas, PaginaControles, PaginaDeterioro, PuntoEvolucion, ResumenCola,
    SugerenciaControl,
)

PLAZO_POR_BANDA = {"alto": 7, "moderado": 30, "bajo": 90}
PLAZO_SIN_EVALUACION = 30
MOTIVO_POR_BANDA = {
    "alto": "Control de riesgo cardiovascular alto",
    "moderado": "Control de seguimiento preventivo",
    "bajo": "Control de rutina",
}
UMBRAL_DETERIORO = 0.10          # 10 puntos del índice (escala 0-1)
UMBRAL_TENDENCIA = 5.0           # puntos (escala 0-100) para hablar de mejora o empeoramiento
DIAS_SEMANA = 7
MAX_DIAS_FUTURO = 730
PERIODOS_PERMITIDOS = (30, 90, 180, 365)
RANGO_BANDA = {"bajo": 1, "moderado": 2, "alto": 3}
PESO_BANDA = {"bajo": 0, "moderado": 150, "alto": 300, None: 0}


class ControlNoEncontrado(LookupError):
    """El control (o el paciente) no existe → 404."""


class EstadoInvalido(ValueError):
    """La operación no aplica al estado actual del control → 409."""


def _indice(p) -> float:
    return round(float(p) * 100, 1)


def _edad(paciente) -> Optional[int]:
    try:
        return calcular_edad(paciente.fecha_nacimiento) if paciente.fecha_nacimiento else None
    except ValueError:
        return None


def _categoria(dias: int) -> str:
    if dias > 0:
        return "vencido"
    if dias == 0:
        return "hoy"
    if dias >= -DIAS_SEMANA:
        return "semana"
    return "proximo"


def _prioridad(categoria: str, dias: int, banda: Optional[str]) -> int:
    base = {"vencido": 3000 + min(dias, 60) * 10, "hoy": 2000,
            "semana": 1000 + (DIAS_SEMANA + dias) * 5, "proximo": 0}[categoria]
    return base + PESO_BANDA.get(banda, 0)


class SeguimientoService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ControlRepository(db)

    # ── Helpers de presentación ────────────────────────────────────────────
    def _respuesta(self, c: Control, hoy: Optional[date] = None) -> ControlResponse:
        hoy = hoy or date.today()
        vencido = c.estado == "pendiente" and c.fecha_programada < hoy
        return ControlResponse(
            id=c.id, paciente_id=c.paciente_id, paciente=c.paciente.nombre_completo,
            documento=c.paciente.documento_identidad, evaluacion_id=c.evaluacion_id,
            atencion_id=c.atencion_id, responsable=c.responsable.nombre if c.responsable else None,
            fecha_programada=c.fecha_programada, motivo=c.motivo, banda_origen=c.banda_origen,
            estado=c.estado, vencido=vencido,
            dias_retraso=(hoy - c.fecha_programada).days if vencido else 0,
            fecha_realizada=c.fecha_realizada, nota_cierre=c.nota_cierre,
            creado_por=c.usuario.nombre if c.usuario else None, created_at=c.created_at,
        )

    def _obtener(self, control_id: int) -> Control:
        c = self.repo.control(control_id)
        if not c:
            raise ControlNoEncontrado("Control no encontrado")
        return c

    def _exigir_pendiente(self, c: Control):
        if c.estado != "pendiente":
            raise EstadoInvalido(f"El control ya está {c.estado}; solo se pueden modificar los pendientes")

    # ── Sugerencia de plazo ────────────────────────────────────────────────
    def sugerir(self, paciente_id: int) -> SugerenciaControl:
        if not self.repo.paciente(paciente_id):
            raise ControlNoEncontrado("Paciente no encontrado")
        hoy = date.today()
        ev = self.repo.evaluacion_vigente(paciente_id)
        if ev:
            banda = ev.clasificacion
            plazo = PLAZO_POR_BANDA[banda]
            sugerida = max(hoy, ev.created_at.date() + timedelta(days=plazo))
            justificacion = (f"Última evaluación en banda {banda} del modelo: se sugiere control "
                             f"a los {plazo} días de la evaluación.")
            motivo = MOTIVO_POR_BANDA[banda]
        else:
            banda, plazo, sugerida = None, PLAZO_SIN_EVALUACION, hoy + timedelta(days=PLAZO_SIN_EVALUACION)
            justificacion = "El paciente aún no tiene evaluaciones: se sugiere un control general a 30 días."
            motivo = "Control general"
        existente = None
        while self.repo.pendiente_en(paciente_id, sugerida) is not None:
            existente = existente or sugerida
            sugerida += timedelta(days=1)       # evita proponer un día que ya tiene control
        return SugerenciaControl(
            paciente_id=paciente_id, banda=banda, evaluacion_id=ev.id if ev else None, plazo_dias=plazo,
            fecha_sugerida=sugerida, motivo_sugerido=motivo, justificacion=justificacion,
            pendiente_existente=existente,
        )

    # ── CRUD de controles ──────────────────────────────────────────────────
    def crear(self, data: ControlCreate, usuario_id: int) -> ControlResponse:
        paciente = self.repo.paciente(data.paciente_id)
        if not paciente:
            raise ValueError("El paciente no existe")
        if not paciente.activo:
            raise ValueError("No se puede programar un control para un paciente inactivo")
        hoy = date.today()
        if data.fecha_programada < hoy:
            raise ValueError("La fecha del control no puede ser anterior a hoy")
        if data.fecha_programada > hoy + timedelta(days=MAX_DIAS_FUTURO):
            raise ValueError("La fecha del control no puede estar a más de 2 años")

        evaluacion = None
        if data.evaluacion_id:
            evaluacion = self.repo.evaluacion(data.evaluacion_id)
            if not evaluacion or evaluacion.paciente_id != paciente.id:
                raise ValueError("La evaluación indicada no existe o no pertenece al paciente")
        if data.atencion_id:
            atencion = self.repo.atencion(data.atencion_id)
            if not atencion or atencion.paciente_id != paciente.id:
                raise ValueError("La atención indicada no existe o no pertenece al paciente")
        responsable_id = data.responsable_id or usuario_id
        responsable = self.repo.usuario(responsable_id)
        if not responsable or not responsable.activo:
            raise ValueError("El responsable no existe o está inactivo")
        if self.repo.pendiente_en(paciente.id, data.fecha_programada):
            raise ValueError("El paciente ya tiene un control pendiente en esa fecha")

        vigente = evaluacion or self.repo.evaluacion_vigente(paciente.id)
        control = Control(
            paciente_id=paciente.id, evaluacion_id=evaluacion.id if evaluacion else None,
            atencion_id=data.atencion_id, usuario_id=usuario_id, responsable_id=responsable_id,
            fecha_programada=data.fecha_programada, motivo=data.motivo,
            banda_origen=vigente.clasificacion if vigente else None, estado="pendiente",
        )
        return self._respuesta(self.repo.crear(control))

    def listar(self, estado: Optional[str], paciente_id: Optional[int], limit: int, offset: int) -> PaginaControles:
        total, filas = self.repo.listar(estado, paciente_id, limit, offset)
        hoy = date.today()
        return PaginaControles(total=total, limit=limit, offset=offset, items=[self._respuesta(c, hoy) for c in filas])

    def completar(self, control_id: int, data: ControlCompletar) -> ControlResponse:
        c = self._obtener(control_id)
        self._exigir_pendiente(c)
        c.estado, c.fecha_realizada = "realizado", datetime.now()
        c.nota_cierre = (data.nota or "").strip() or None
        return self._respuesta(self.repo.guardar(c))

    def cancelar(self, control_id: int, data: ControlCancelar) -> ControlResponse:
        c = self._obtener(control_id)
        self._exigir_pendiente(c)
        c.estado, c.nota_cierre = "cancelado", data.motivo.strip()
        return self._respuesta(self.repo.guardar(c))

    def reprogramar(self, control_id: int, data: ControlReprogramar) -> ControlResponse:
        c = self._obtener(control_id)
        self._exigir_pendiente(c)
        hoy = date.today()
        if data.fecha_programada < hoy:
            raise ValueError("La nueva fecha no puede ser anterior a hoy")
        if data.fecha_programada > hoy + timedelta(days=MAX_DIAS_FUTURO):
            raise ValueError("La fecha del control no puede estar a más de 2 años")
        otro = self.repo.pendiente_en(c.paciente_id, data.fecha_programada)
        if otro and otro.id != c.id:
            raise ValueError("El paciente ya tiene un control pendiente en esa fecha")
        c.fecha_programada = data.fecha_programada
        if data.motivo:
            c.motivo = " ".join(data.motivo.split())
        return self._respuesta(self.repo.guardar(c))

    # ── Cola de prioridad ──────────────────────────────────────────────────
    def cola(self, categoria: Optional[str], distrito_id: Optional[int], q: Optional[str],
             responsable_id: Optional[int], limit: int, offset: int) -> ColaSeguimiento:
        hoy = date.today()
        items: list[ItemCola] = []
        for control, pac, distrito, banda, p, responsable in self.repo.pendientes_con_contexto(
                distrito_id, q, responsable_id):
            dias = (hoy - control.fecha_programada).days
            cat = _categoria(dias)
            banda = banda or control.banda_origen
            items.append(ItemCola(
                control_id=control.id, paciente_id=pac.id, paciente=pac.nombre_completo,
                documento=pac.documento_identidad, edad=_edad(pac), distrito=distrito, banda=banda,
                indice=_indice(p) if p is not None else None, fecha_programada=control.fecha_programada,
                motivo=control.motivo, responsable=responsable, categoria=cat, dias=dias,
                prioridad=_prioridad(cat, dias, banda),
            ))
        items.sort(key=lambda i: (-i.prioridad, i.fecha_programada, i.control_id))
        resumen = ResumenCola(total=len(items))
        for i in items:
            if i.categoria == "vencido":
                resumen.vencidos += 1
            elif i.categoria == "hoy":
                resumen.hoy += 1
            elif i.categoria == "semana":
                resumen.semana += 1
            else:
                resumen.proximos += 1
        visibles = [i for i in items if not categoria or i.categoria == categoria]
        return ColaSeguimiento(resumen=resumen, total=len(visibles), limit=limit, offset=offset,
                               items=visibles[offset:offset + limit])

    # ── Brechas de seguimiento ─────────────────────────────────────────────
    def brechas(self, distrito_id: Optional[int], q: Optional[str], limit: int = 100) -> PaginaBrechas:
        ahora = datetime.now()
        filas = self.repo.brechas(distrito_id, q)
        items = [
            ItemBrecha(
                paciente_id=pac.id, paciente=pac.nombre_completo, documento=pac.documento_identidad,
                edad=_edad(pac), distrito=distrito, banda=ev.clasificacion, indice=_indice(ev.probabilidad),
                evaluacion_id=ev.id, fecha_evaluacion=ev.created_at,
                dias_desde_evaluacion=max(0, (ahora - ev.created_at).days),
                plazo_sugerido_dias=PLAZO_POR_BANDA[ev.clasificacion],
            )
            for pac, distrito, ev in filas
        ]
        return PaginaBrechas(total=len(items), items=items[:limit])

    # ── Deterioro ──────────────────────────────────────────────────────────
    def deterioros(self, dias: int) -> PaginaDeterioro:
        if dias not in PERIODOS_PERMITIDOS:
            raise ValueError(f"Periodo no permitido. Usa uno de: {', '.join(map(str, PERIODOS_PERMITIDOS))}")
        filas = self.repo.deterioros(date.today() - timedelta(days=dias - 1), UMBRAL_DETERIORO)
        vistos: dict[int, ItemDeterioro] = {}
        for (eid, pid, fecha, p, banda, p_ant, banda_ant, pac, distrito) in filas:   # de la más reciente a la más antigua
            if pid in vistos:
                continue                        # solo el último deterioro de cada paciente
            sube_banda = RANGO_BANDA[banda] > RANGO_BANDA[banda_ant]
            vistos[pid] = ItemDeterioro(
                paciente_id=pid, paciente=pac.nombre_completo, documento=pac.documento_identidad,
                distrito=distrito, evaluacion_id=eid, fecha=fecha, banda_anterior=banda_ant,
                banda_actual=banda, indice_anterior=_indice(p_ant), indice_actual=_indice(p),
                cambio=round((float(p) - float(p_ant)) * 100, 1),
                motivo="Sube de banda" if sube_banda else "Aumento del índice", tiene_control_pendiente=False,
            )
        con_control = self.repo.pacientes_con_pendiente(list(vistos))
        items = list(vistos.values())
        for i in items:
            i.tiene_control_pendiente = i.paciente_id in con_control
        # Primero los que no tienen control, luego por magnitud del cambio
        items.sort(key=lambda i: (i.tiene_control_pendiente, -RANGO_BANDA[i.banda_actual], -i.cambio))
        return PaginaDeterioro(dias=dias, total=len(items), items=items)

    # ── Evolución del paciente ─────────────────────────────────────────────
    def evolucion(self, paciente_id: int) -> EvolucionPaciente:
        pac = self.repo.paciente(paciente_id)
        if not pac:
            raise ControlNoEncontrado("Paciente no encontrado")
        evaluaciones = self.repo.evaluaciones_de(paciente_id)
        puntos: list[PuntoEvolucion] = []
        previo = None
        for e in evaluaciones:
            indice = _indice(e.probabilidad)
            puntos.append(PuntoEvolucion(
                evaluacion_id=e.id, fecha=e.created_at, indice=indice, banda=e.clasificacion, edad=e.edad,
                cambio=round(indice - previo, 1) if previo is not None else None,
            ))
            previo = indice

        tendencia, resumen = self._tendencia(puntos)
        eventos = [EventoLinea(tipo="evaluacion", fecha=p.fecha, titulo=f"Evaluación: banda {p.banda}",
                               detalle=f"Índice del modelo {p.indice}", banda=p.banda, referencia_id=p.evaluacion_id)
                   for p in puntos]
        eventos += [EventoLinea(tipo="atencion", fecha=a.created_at, titulo="Atención en consultorio",
                                detalle=(a.diagnostico or "")[:140], referencia_id=a.id)
                    for a in self.repo.atenciones_de(paciente_id)]
        controles = self.repo.controles_de(paciente_id)
        hoy = date.today()
        for c in controles:
            estado = "vencido" if c.estado == "pendiente" and c.fecha_programada < hoy else c.estado
            eventos.append(EventoLinea(
                tipo="control", fecha=c.fecha_realizada or datetime.combine(c.fecha_programada, datetime.min.time()),
                titulo=f"Control {estado}: {c.motivo}",
                detalle=c.nota_cierre if c.estado != "pendiente" else f"Programado para el {c.fecha_programada:%d/%m/%Y}",
                banda=c.banda_origen, estado=estado, referencia_id=c.id,
            ))
        eventos.sort(key=lambda e: e.fecha, reverse=True)
        proximos = [c.fecha_programada for c in controles if c.estado == "pendiente"]
        distrito = pac.distrito.nombre if pac.distrito else None
        return EvolucionPaciente(
            paciente_id=pac.id, paciente=pac.nombre_completo, documento=pac.documento_identidad,
            edad=_edad(pac), distrito=distrito, tendencia=tendencia, resumen_tendencia=resumen,
            banda_actual=puntos[-1].banda if puntos else None, indice_actual=puntos[-1].indice if puntos else None,
            proximo_control=min(proximos) if proximos else None, puntos=puntos, linea_tiempo=eventos,
        )

    @staticmethod
    def _tendencia(puntos: list[PuntoEvolucion]) -> tuple[str, str]:
        if len(puntos) < 2:
            return "sin_datos", "Una sola evaluación: aún no hay tendencia que comparar."
        antes, ahora = puntos[-2], puntos[-1]
        delta = round(ahora.indice - antes.indice, 1)
        cambio_banda = RANGO_BANDA[ahora.banda] - RANGO_BANDA[antes.banda]
        if cambio_banda > 0 or delta >= UMBRAL_TENDENCIA:
            texto = f"El índice pasó de {antes.indice} a {ahora.indice}"
            texto += f" y subió de banda ({antes.banda} → {ahora.banda})." if cambio_banda > 0 else "."
            return "empeora", texto
        if cambio_banda < 0 or delta <= -UMBRAL_TENDENCIA:
            texto = f"El índice pasó de {antes.indice} a {ahora.indice}"
            texto += f" y bajó de banda ({antes.banda} → {ahora.banda})." if cambio_banda < 0 else "."
            return "mejora", texto
        return "estable", f"El índice se mantiene alrededor de {ahora.indice} ({delta:+}) en banda {ahora.banda}."

    # ── Indicadores ────────────────────────────────────────────────────────
    def indicadores(self, dias: int) -> IndicadoresSeguimiento:
        if dias not in PERIODOS_PERMITIDOS:
            raise ValueError(f"Periodo no permitido. Usa uno de: {', '.join(map(str, PERIODOS_PERMITIDOS))}")
        hoy = date.today()
        desde = hoy - timedelta(days=dias - 1)
        r = self.repo
        pend = Control.estado == "pendiente"
        exigibles = (Control.fecha_programada >= desde, Control.fecha_programada <= hoy, Control.estado != "cancelado")
        programados = r.conteo(*exigibles)
        realizados = r.conteo(*exigibles, Control.estado == "realizado")
        atrasos = []
        for programada, hecha in r.realizados_en(desde, hoy):
            if hecha:
                atrasos.append(max(0, (hecha.date() - programada).days))
        con_atraso = [a for a in atrasos if a > 0]
        return IndicadoresSeguimiento(
            periodo_dias=dias, desde=desde, hasta=hoy,
            pendientes=r.conteo(pend), vencidos=r.conteo(pend, Control.fecha_programada < hoy),
            para_hoy=r.conteo(pend, Control.fecha_programada == hoy),
            proximos_7_dias=r.conteo(pend, Control.fecha_programada > hoy,
                                     Control.fecha_programada <= hoy + timedelta(days=DIAS_SEMANA)),
            programados_en_periodo=programados, realizados_en_periodo=realizados,
            cancelados_en_periodo=r.conteo(Control.fecha_programada >= desde, Control.fecha_programada <= hoy,
                                           Control.estado == "cancelado"),
            cumplimiento=round(realizados * 100 / programados, 1) if programados else 0.0,
            atraso_promedio_dias=round(sum(con_atraso) / len(con_atraso), 1) if con_atraso else 0.0,
            pacientes_alto_sin_control=r.contar_brechas(),
            deterioros_recientes=self.deterioros(dias).total,
        )
