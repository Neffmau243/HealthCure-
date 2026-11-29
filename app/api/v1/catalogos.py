"""
catalogos.py — ENDPOINTS DE CATÁLOGOS (OPCIONES PARA EL MÉDICO)

Rutas:
  GET /api/v1/catalogos/distritos     → Distritos ACTIVOS (dropdown)
  GET /api/v1/catalogos/localidades   → Localidades ACTIVAS (dropdown)

Estos endpoints NO permiten crear/editar catálogos — el doctor solo
LEE las opciones que el admin ya registró. El CRUD de catálogos vive
en /api/v1/admin/* (solo accesible con rol admin).

Autenticación: requiere token JWT (cualquier rol autenticado).
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services import cie10_service
from app.services.catalogo_service import CatalogoService
from app.schemas.catalogo import DistritoResponse, LocalidadResponse
from app.schemas.cie10 import CodigoCie10
from app.api.deps import get_current_user, require_clinico

router = APIRouter(prefix="/catalogos", tags=["Catálogos"])


@router.get("/distritos", response_model=list[DistritoResponse])
def list_distritos(
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    """
    Retorna los DISTRITOS ACTIVOS, ordenados alfabéticamente.

    Uso: el frontend carga aquí el dropdown "Distrito" del formulario
    de registro de paciente. Los distritos desactivados por el admin
    no aparecen.

    Ejemplo: GET /api/v1/catalogos/distritos
    """
    service = CatalogoService(db)
    return service.list_distritos()


@router.get("/localidades", response_model=list[LocalidadResponse])
def list_localidades(
    distrito_id: int | None = None,
    db: Session = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    """
    Retorna las LOCALIDADES ACTIVAS.

    Query param opcional:
      - distrito_id=1 → solo las localidades de ESE distrito
        (dropdown encadenado: primero eliges distrito, luego localidad)
      - sin parámetro → todas las localidades activas

    Ejemplos:
      GET /api/v1/catalogos/localidades
      GET /api/v1/catalogos/localidades?distrito_id=1
    """
    service = CatalogoService(db)
    return service.list_localidades(distrito_id=distrito_id)


@router.get("/cie10", response_model=list[CodigoCie10])
def buscar_codigos_cie10(
    q: str = Query(..., min_length=3, max_length=80, description="Parte del diagnóstico (sin datos del paciente)"),
    limite: int = Query(default=10, ge=1, le=20),
    _user: dict = Depends(require_clinico),
):
    """
    Busca códigos CIE-10 para el autocomplete del diagnóstico.

    Consulta el catálogo público de la NLM (gratuito, sin API key) desde el
    backend, para que la clave y la lógica queden del lado del servidor.

    Solo personal de salud (igual que el resto de rutas clínicas): el
    administrador no registra diagnósticos.

    ⚠️ Solo se envía el término diagnóstico: nombre, documento e historia
    clínica del paciente NUNCA viajan a este servicio externo.

    Ejemplo: GET /api/v1/catalogos/cie10?q=hipertension&limite=5
    Retorna 200 con la lista de coincidencias (puede venir vacía).
    Retorna 503 si el catálogo externo no responde.
    """
    try:
        return cie10_service.buscar_cie10(q, limite)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except cie10_service.Cie10NoDisponible as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))