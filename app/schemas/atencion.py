"""
atencion.py — SCHEMAS (DTOs) PARA ATENCIONES DEL CONSULTORIO

Contratos de entrada/salida del acto médico:
  - AtencionCreate   → registrar el diagnóstico/tratamiento de una consulta
  - AtencionResponse → lo que se retorna al frontend

La atención referencia al paciente (obligatorio) y opcionalmente a la
evaluación cardíaca que la originó.
"""
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Optional
from datetime import datetime
from app.core.clinica import TipoAtencion, GrupoEtario, CondicionMaterna, LugarAtencion
from app.schemas.clinica import ObservacionesClinicas, AlertaClinica
from app.schemas.contexto_paciente import DatosMaternos


class AtencionCreate(BaseModel):
    """
    DTO de ENTRADA — registrar una atención.

    Ejemplo JSON:
    {
        "paciente_id": 1,
        "evaluacion_id": 8,
        "diagnostico": "HTA no controlada + dislipidemia mixta.",
        "tratamiento": "Losartán 50mg cada 12h por 30 días.",
        "indicaciones": "Dieta hiposódica y control en 15 días."
    }
    """
    paciente_id: int = Field(..., gt=0)

    evaluacion_id: Optional[int] = Field(None, gt=0)
    # Opcional: la evaluación que se revisó en esta consulta

    diagnostico: str = Field(..., min_length=3, max_length=2000)

    tratamiento: str = Field(..., min_length=3, max_length=2000)

    indicaciones: Optional[str] = Field(None, max_length=2000)

    # Código CIE-10 del diagnóstico principal (opcional). Lo elige el médico en
    # el autocomplete del consultorio y se imprime en la casilla del FUA.
    cie10: Optional[str] = Field(None, max_length=10)

    @field_validator("cie10")
    @classmethod
    def _normalizar_cie10(cls, valor: Optional[str]) -> Optional[str]:
        """Acepta I10, E11.9 o i10; convierte vacíos en None y rechaza basura."""
        if valor is None:
            return None
        codigo = valor.strip().upper()
        if not codigo:
            return None
        if not re.fullmatch(r"[A-Z][0-9]{2}(\.[0-9A-Z]{1,4})?", codigo):
            raise ValueError("El código CIE-10 no tiene un formato válido (ej: I10, E11.9)")
        return codigo

    tipo_atencion: TipoAtencion = TipoAtencion.ambulatoria
    lugar_atencion: LugarAtencion = LugarAtencion.intramural
    condicion_materna: CondicionMaterna = CondicionMaterna.ninguna
    datos_maternos: Optional[DatosMaternos] = None
    observaciones_clinicas: Optional[ObservacionesClinicas] = None
    # Reutilización explícita y verificada; nunca se heredan signos automáticamente.
    usar_observaciones_evaluacion: bool = False


class AtencionResponse(BaseModel):
    """
    DTO de SALIDA — atención completa para el frontend.

    Ejemplo JSON:
    {
        "id": 1,
        "paciente_id": 1,
        "paciente_nombre": "PÉREZ RODRÍGUEZ, Juan",
        "evaluacion_id": 8,
        "usuario_id": 2,
        "diagnostico": "HTA no controlada + dislipidemia mixta.",
        "tratamiento": "Losartán 50mg cada 12h por 30 días.",
        "indicaciones": "Dieta hiposódica y control en 15 días.",
        "created_at": "2026-10-06T10:30:00",
        "updated_at": "2026-10-06T10:30:00"
    }
    """
    id: int
    paciente_id: int
    paciente_nombre: Optional[str] = None   # Resuelto del ORM (display)
    evaluacion_id: Optional[int] = None
    usuario_id: int
    diagnostico: str
    tratamiento: str
    indicaciones: Optional[str] = None
    cie10: Optional[str] = None
    tipo_atencion: Optional[TipoAtencion] = None
    lugar_atencion: Optional[LugarAtencion] = None
    grupo_etario: Optional[GrupoEtario] = None
    condicion_materna: Optional[CondicionMaterna] = None
    edad_al_atender: Optional[int] = None
    observaciones_clinicas: Optional[ObservacionesClinicas] = None
    alerta_clinica: Optional[AlertaClinica] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_validator("paciente_nombre", mode="before")
    @classmethod
    def _extraer_nombre_paciente(cls, v):
        """
        Si llega un objeto ORM Paciente en vez del nombre, extrae
        nombre_completo. Si ya es string (o None), lo deja igual.
        """
        if hasattr(v, "nombre_completo"):
            return v.nombre_completo
        return v

    # Pydantic v2: ConfigDict reemplaza al `class Config` deprecado.
    model_config = ConfigDict(from_attributes=True)
