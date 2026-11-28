"""
seguimiento.py — ENDPOINTS DE SEGUIMIENTO Y CONTINUIDAD DEL CUIDADO

Rutas (todas requieren JWT):
  GET   /api/v1/seguimiento/sugerencia?paciente_id=     → plazo sugerido según la banda del modelo
  POST  /api/v1/seguimiento/controles                   → programar un control
  GET   /api/v1/seguimiento/controles                   → listado (estado, paciente_id)
  PATCH /api/v1/seguimiento/controles/{id}/completar    → marcar como realizado
  PATCH /api/v1/seguimiento/controles/{id}/cancelar     → cancelar (con motivo)
  PATCH /api/v1/seguimiento/controles/{id}/reprogramar  → cambiar fecha/motivo
  GET   /api/v1/seguimiento/cola                        → cola de prioridad (vencidos, hoy, semana…)
  GET   /api/v1/seguimiento/brechas                     → banda alta sin ningún control pendiente
  GET   /api/v1/seguimiento/deterioro?dias=             → pacientes que empeoraron
  GET   /api/v1/seguimiento/pacientes/{id}/evolucion    → serie del índice y línea de tiempo
  GET   /api/v1/seguimiento/indicadores?dias=           → cumplimiento, atrasos y pendientes
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_clinico
from app.core.database import get_db
from app.schemas.seguimiento import (
    ColaSeguimiento, ControlCancelar, ControlCompletar, ControlCreate, ControlReprogramar,
    ControlResponse, EvolucionPaciente, IndicadoresSeguimiento, PaginaBrechas, PaginaControles,
    PaginaDeterioro, SugerenciaControl,
)
from app.services.seguimiento_service import (
    ControlNoEncontrado, EstadoInvalido, PERIODOS_PERMITIDOS, SeguimientoService,
)

router = APIRouter(prefix="/seguimiento", tags=["Seguimiento"])

PERIODO = Query(default=90, description=f"Periodo en días: {', '.join(map(str, PERIODOS_PERMITIDOS))}")


def _http(e: Exception) -> HTTPException:
    if isinstance(e, ControlNoEncontrado):
        return HTTPException(status.HTTP_404_NOT_FOUND, str(e))
    if isinstance(e, EstadoInvalido):
        return HTTPException(status.HTTP_409_CONFLICT, str(e))
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(e))


@router.get("/sugerencia", response_model=SugerenciaControl)
def sugerencia(paciente_id: int = Query(..., ge=1), db: Session = Depends(get_db),
               _u: dict = Depends(require_clinico)):
    """Fecha y motivo propuestos para el próximo control, según la última banda del modelo."""
    try:
        return SeguimientoService(db).sugerir(paciente_id)
    except (ValueError, LookupError) as e:
        raise _http(e)


@router.post("/controles", response_model=ControlResponse, status_code=status.HTTP_201_CREATED)
def crear_control(data: ControlCreate, db: Session = Depends(get_db), user: dict = Depends(require_clinico)):
    """Programa un control. 400 si la fecha es pasada, el paciente no existe o ya hay uno ese día."""
    try:
        return SeguimientoService(db).crear(data, user["id"])
    except (ValueError, LookupError) as e:
        raise _http(e)


@router.get("/controles", response_model=PaginaControles)
def listar_controles(
    estado: Optional[str] = Query(default=None, pattern="^(pendiente|realizado|cancelado)$"),
    paciente_id: Optional[int] = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db), _u: dict = Depends(require_clinico),
):
    return SeguimientoService(db).listar(estado, paciente_id, limit, offset)


@router.patch("/controles/{control_id}/completar", response_model=ControlResponse)
def completar_control(control_id: int, data: ControlCompletar, db: Session = Depends(get_db),
                      _u: dict = Depends(require_clinico)):
    try:
        return SeguimientoService(db).completar(control_id, data)
    except (ValueError, LookupError) as e:
        raise _http(e)


@router.patch("/controles/{control_id}/cancelar", response_model=ControlResponse)
def cancelar_control(control_id: int, data: ControlCancelar, db: Session = Depends(get_db),
                     _u: dict = Depends(require_clinico)):
    try:
        return SeguimientoService(db).cancelar(control_id, data)
    except (ValueError, LookupError) as e:
        raise _http(e)


@router.patch("/controles/{control_id}/reprogramar", response_model=ControlResponse)
def reprogramar_control(control_id: int, data: ControlReprogramar, db: Session = Depends(get_db),
                        _u: dict = Depends(require_clinico)):
    try:
        return SeguimientoService(db).reprogramar(control_id, data)
    except (ValueError, LookupError) as e:
        raise _http(e)


@router.get("/cola", response_model=ColaSeguimiento)
def cola(
    categoria: Optional[str] = Query(default=None, pattern="^(vencido|hoy|semana|proximo)$"),
    distrito_id: Optional[int] = Query(default=None, ge=1),
    responsable_id: Optional[int] = Query(default=None, ge=1),
    q: Optional[str] = Query(default=None, max_length=80, description="Nombre o documento"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db), _u: dict = Depends(require_clinico),
):
    """Controles pendientes ordenados por urgencia: vencidos, de hoy, de la semana y próximos."""
    return SeguimientoService(db).cola(categoria, distrito_id, q, responsable_id, limit, offset)


@router.get("/brechas", response_model=PaginaBrechas)
def brechas(
    distrito_id: Optional[int] = Query(default=None, ge=1),
    q: Optional[str] = Query(default=None, max_length=80),
    db: Session = Depends(get_db), _u: dict = Depends(require_clinico),
):
    """Pacientes cuya última evaluación es de banda alta y no tienen ningún control pendiente."""
    return SeguimientoService(db).brechas(distrito_id, q)


@router.get("/deterioro", response_model=PaginaDeterioro)
def deterioro(dias: int = Query(default=30), db: Session = Depends(get_db), _u: dict = Depends(require_clinico)):
    """Pacientes que subieron de banda o aumentaron el índice 10 puntos o más entre dos evaluaciones."""
    try:
        return SeguimientoService(db).deterioros(dias)
    except ValueError as e:
        raise _http(e)


@router.get("/pacientes/{paciente_id}/evolucion", response_model=EvolucionPaciente)
def evolucion(paciente_id: int, db: Session = Depends(get_db), _u: dict = Depends(require_clinico)):
    try:
        return SeguimientoService(db).evolucion(paciente_id)
    except (ValueError, LookupError) as e:
        raise _http(e)


@router.get("/indicadores", response_model=IndicadoresSeguimiento)
def indicadores(dias: int = PERIODO, db: Session = Depends(get_db), _u: dict = Depends(get_current_user)):
    try:
        return SeguimientoService(db).indicadores(dias)
    except ValueError as e:
        raise _http(e)
