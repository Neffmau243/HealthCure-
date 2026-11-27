"""
auditoria.py — ENDPOINTS DE LA BITÁCORA DE AUDITORÍA (solo ADMIN)

Rutas (todas exigen rol admin):
  GET /api/v1/auditoria/eventos     → bitácora filtrable y paginada
  GET /api/v1/auditoria/resumen     → KPIs y series para los gráficos
  GET /api/v1/auditoria/verificar   → comprueba la cadena de hashes (detecta alteraciones)
  GET /api/v1/auditoria/export      → CSV con los mismos filtros

No existen rutas POST/PUT/DELETE: la bitácora la escribe solo el middleware.
"""
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.schemas.auditoria import EventoAuditoria, PaginaAuditoria, ResumenAuditoria, VerificacionIntegridad
from app.services.auditoria_service import PERIODOS_PERMITIDOS, AuditoriaService

router = APIRouter(prefix="/auditoria", tags=["Auditoría"])


def _bad_request(e: ValueError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


def _filtros(
    desde: Optional[date] = None,
    hasta: Optional[date] = None,
    usuario_id: Optional[int] = Query(default=None, ge=1),
    modulo: Optional[str] = Query(default=None, max_length=30),
    accion: Optional[str] = Query(default=None, max_length=20),
    exito: Optional[bool] = None,
    entidad: Optional[str] = Query(default=None, max_length=30),
    entidad_id: Optional[int] = Query(default=None, ge=1),
    q: Optional[str] = Query(default=None, max_length=80),
) -> dict:
    return dict(desde=desde, hasta=hasta, usuario_id=usuario_id, modulo=modulo, accion=accion,
                exito=exito, entidad=entidad, entidad_id=entidad_id, q=q)


@router.get("/eventos", response_model=PaginaAuditoria)
def listar_eventos(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    filtros: dict = Depends(_filtros),
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    try:
        return AuditoriaService(db).listar(limit, offset, **filtros)
    except ValueError as e:
        raise _bad_request(e)


@router.get("/resumen", response_model=ResumenAuditoria)
def resumen(
    dias: int = Query(default=30, description=f"Periodo en días: {', '.join(map(str, PERIODOS_PERMITIDOS))}"),
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    try:
        return AuditoriaService(db).resumen(dias)
    except ValueError as e:
        raise _bad_request(e)


@router.get("/verificar", response_model=VerificacionIntegridad)
def verificar(db: Session = Depends(get_db), _admin: dict = Depends(require_admin)):
    return AuditoriaService(db).verificar()


@router.get("/export")
def exportar(
    filtros: dict = Depends(_filtros),
    db: Session = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    try:
        contenido = AuditoriaService(db).exportar_csv(**filtros)
    except ValueError as e:
        raise _bad_request(e)
    nombre = f"auditoria_{datetime.now():%Y%m%d_%H%M}.csv"
    return Response(
        content=contenido.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )
