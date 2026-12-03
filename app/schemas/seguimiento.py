"""
seguimiento.py — SCHEMAS (DTOs) DEL MÓDULO DE SEGUIMIENTO

Entrada:  ControlCreate, ControlCompletar, ControlCancelar, ControlReprogramar
Salida:   ControlResponse, SugerenciaControl, ItemCola, ColaSeguimiento,
          ItemBrecha, ItemDeterioro, EvolucionPaciente, IndicadoresSeguimiento

Las bandas (bajo / moderado / alto) son las del modelo de ML; el índice es una
puntuación de 0 a 1 que ordena el riesgo, no una probabilidad de enfermedad.
"""
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

Banda = Literal["bajo", "moderado", "alto"]
Categoria = Literal["vencido", "hoy", "semana", "proximo"]


# ── Entrada ────────────────────────────────────────────────────────────────
class ControlCreate(BaseModel):
    paciente_id: int = Field(..., gt=0)
    fecha_programada: date
    motivo: str = Field(..., min_length=3, max_length=200)
    evaluacion_id: Optional[int] = Field(None, gt=0)
    atencion_id: Optional[int] = Field(None, gt=0)
    responsable_id: Optional[int] = Field(None, gt=0)

    @field_validator("motivo")
    @classmethod
    def _limpiar_motivo(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 3:
            raise ValueError("El motivo debe tener al menos 3 caracteres")
        return v


class ControlCompletar(BaseModel):
    nota: Optional[str] = Field(None, max_length=2000)


class ControlCancelar(BaseModel):
    motivo: str = Field(..., min_length=3, max_length=500)


class ControlReprogramar(BaseModel):
    fecha_programada: date
    motivo: Optional[str] = Field(None, min_length=3, max_length=200)


# ── Salida ─────────────────────────────────────────────────────────────────
class ControlResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    paciente_id: int
    paciente: str
    documento: str
    evaluacion_id: Optional[int] = None
    atencion_id: Optional[int] = None
    responsable: Optional[str] = None
    fecha_programada: date
    motivo: str
    banda_origen: Optional[Banda] = None
    estado: Literal["pendiente", "realizado", "cancelado"]
    vencido: bool
    dias_retraso: int = 0                  # > 0 si está vencido
    fecha_realizada: Optional[datetime] = None
    nota_cierre: Optional[str] = None
    creado_por: Optional[str] = None
    created_at: datetime


class PaginaControles(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[ControlResponse]


class SugerenciaControl(BaseModel):
    paciente_id: int
    banda: Optional[Banda] = None
    evaluacion_id: Optional[int] = None
    plazo_dias: int
    fecha_sugerida: date
    motivo_sugerido: str
    justificacion: str
    pendiente_existente: Optional[date] = None   # ya tiene un control pendiente en esa fecha


class ItemCola(BaseModel):
    control_id: int
    paciente_id: int
    paciente: str
    documento: str
    edad: Optional[int] = None
    distrito: Optional[str] = None
    banda: Optional[Banda] = None          # banda vigente (última evaluación)
    indice: Optional[float] = None         # índice 0-100 de la última evaluación
    fecha_programada: date
    motivo: str
    responsable: Optional[str] = None
    categoria: Categoria
    dias: int                              # días de retraso (+) o que faltan (−)
    prioridad: int                         # mayor = más urgente


class ResumenCola(BaseModel):
    vencidos: int = 0
    hoy: int = 0
    semana: int = 0
    proximos: int = 0
    total: int = 0


class ColaSeguimiento(BaseModel):
    resumen: ResumenCola
    total: int
    limit: int
    offset: int
    items: list[ItemCola]


class ItemBrecha(BaseModel):
    paciente_id: int
    paciente: str
    documento: str
    edad: Optional[int] = None
    distrito: Optional[str] = None
    banda: Banda
    indice: float
    evaluacion_id: int
    fecha_evaluacion: datetime
    dias_desde_evaluacion: int
    plazo_sugerido_dias: int


class PaginaBrechas(BaseModel):
    total: int
    items: list[ItemBrecha]


class ItemDeterioro(BaseModel):
    paciente_id: int
    paciente: str
    documento: str
    distrito: Optional[str] = None
    evaluacion_id: int
    fecha: datetime
    banda_anterior: Banda
    banda_actual: Banda
    indice_anterior: float
    indice_actual: float
    cambio: float                          # puntos de índice (0-100)
    motivo: str                            # "Sube de banda" | "Aumento del índice"
    tiene_control_pendiente: bool


class PaginaDeterioro(BaseModel):
    dias: int
    total: int
    items: list[ItemDeterioro]


class PuntoEvolucion(BaseModel):
    evaluacion_id: int
    fecha: datetime
    indice: float
    banda: Banda
    edad: int
    cambio: Optional[float] = None         # vs. la evaluación anterior (puntos)


class EventoLinea(BaseModel):
    tipo: Literal["evaluacion", "atencion", "control"]
    fecha: datetime
    titulo: str
    detalle: Optional[str] = None
    banda: Optional[Banda] = None
    estado: Optional[str] = None
    referencia_id: int


class EvolucionPaciente(BaseModel):
    paciente_id: int
    paciente: str
    documento: str
    edad: Optional[int] = None
    distrito: Optional[str] = None
    tendencia: Literal["mejora", "estable", "empeora", "sin_datos"]
    resumen_tendencia: str
    banda_actual: Optional[Banda] = None
    indice_actual: Optional[float] = None
    proximo_control: Optional[date] = None
    puntos: list[PuntoEvolucion]
    linea_tiempo: list[EventoLinea]


class IndicadoresSeguimiento(BaseModel):
    periodo_dias: int
    desde: date
    hasta: date
    pendientes: int
    vencidos: int
    para_hoy: int
    proximos_7_dias: int
    programados_en_periodo: int            # con fecha ya cumplida (<= hoy) dentro del periodo
    realizados_en_periodo: int
    cancelados_en_periodo: int
    cumplimiento: float                    # % realizados sobre los exigibles
    atraso_promedio_dias: float            # solo de los realizados con atraso
    pacientes_alto_sin_control: int
    deterioros_recientes: int
