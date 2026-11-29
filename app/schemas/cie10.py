"""
cie10.py — SCHEMA: UN CÓDIGO CIE-10 DEL CATÁLOGO DE DIAGNÓSTICOS

Lo devuelve GET /api/v1/catalogos/cie10 y el frontend lo usa en el
autocomplete del diagnóstico del consultorio.

El código elegido se guarda en la atención y se imprime en la casilla
de CIE-10 del FUA oficial (ver fua_oficial.py).
"""
from pydantic import BaseModel, Field


class CodigoCie10(BaseModel):
    """Un código del catálogo con su descripción oficial."""

    codigo: str = Field(..., description="Código CIE-10 (ej: I10)")
    descripcion: str = Field(..., description="Descripción oficial del código")
