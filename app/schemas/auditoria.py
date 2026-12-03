"""
auditoria.py — SCHEMAS (DTOs) DE LA BITÁCORA DE AUDITORÍA

Todas las respuestas son de solo lectura: la API no permite crear, editar ni
borrar registros de auditoría. Los registros los escribe automáticamente el
middleware (app/middleware/auditoria.py).
"""
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class EventoAuditoria(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fecha: datetime
    usuario_id: Optional[int] = None
    usuario: Optional[str] = None
    rol: Optional[str] = None
    accion: str
    modulo: str
    entidad: Optional[str] = None
    entidad_id: Optional[int] = None
    descripcion: str
    metodo: str
    ruta: str
    codigo_estado: int
    exito: bool
    ip: Optional[str] = None
    user_agent: Optional[str] = None
    detalle: Optional[str] = None
    hash: str
    hash_previo: Optional[str] = None


class PaginaAuditoria(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[EventoAuditoria]


class ConteoClave(BaseModel):
    clave: str
    total: int


class PuntoActividad(BaseModel):
    fecha: date
    total: int
    fallidos: int


class ResumenAuditoria(BaseModel):
    periodo_dias: int
    desde: date
    hasta: date
    total_eventos: int
    usuarios_activos: int
    accesos_fallidos: int            # intentos de inicio de sesión rechazados
    acciones_rechazadas: int         # eventos con exito = falso (401, 403, 4xx)
    consultas_clinicas: int          # lecturas de datos de pacientes
    descargas_exportaciones: int     # FUA y archivos exportados
    cambios_de_datos: int            # crear / editar / activar / desactivar
    serie_diaria: list[PuntoActividad]
    por_modulo: list[ConteoClave]
    por_accion: list[ConteoClave]
    por_usuario: list[ConteoClave]


class VerificacionIntegridad(BaseModel):
    valido: bool
    verificados: int
    total: int
    primer_error_id: Optional[int] = None
    mensaje: str
