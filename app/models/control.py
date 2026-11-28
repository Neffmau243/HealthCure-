"""
control.py — MODELO: CONTROLES DE SEGUIMIENTO DEL PACIENTE

Un control es una cita de seguimiento programada después de una evaluación o
una atención: "volver en N días para revisar la presión". Es lo que permite
saber a quién hay que llamar, quién se atrasó y quién nunca volvió.

Estados guardados:  pendiente · realizado · cancelado
"Vencido" NO se guarda: se calcula (pendiente con fecha anterior a hoy), así
nunca queda desactualizado.

banda_origen = banda del modelo (bajo/moderado/alto) vigente cuando se programó;
sirve para priorizar la cola de trabajo. Es una instantánea, no cambia después.
"""
from datetime import datetime
from sqlalchemy import (
    BigInteger, Column, Date, DateTime, ForeignKey, Index, String, Text, func
)
from sqlalchemy.orm import relationship

from app.core.database import Base

ESTADOS_CONTROL = ("pendiente", "realizado", "cancelado")


class Control(Base):
    __tablename__ = "controles"

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    paciente_id = Column(BigInteger, ForeignKey("pacientes.id"), nullable=False)
    evaluacion_id = Column(BigInteger, ForeignKey("evaluaciones.id"), nullable=True)
    atencion_id = Column(BigInteger, ForeignKey("atenciones.id"), nullable=True)

    usuario_id = Column(BigInteger, ForeignKey("usuarios.id"), nullable=False)
    # Quién lo programó (trazabilidad)
    responsable_id = Column(BigInteger, ForeignKey("usuarios.id"), nullable=True)
    # Profesional a cargo del control (por defecto, quien lo programó)

    fecha_programada = Column(Date, nullable=False)
    motivo = Column(String(200), nullable=False)
    banda_origen = Column(String(10), nullable=True)

    estado = Column(String(15), nullable=False, default="pendiente", server_default="pendiente")
    fecha_realizada = Column(DateTime, nullable=True)
    nota_cierre = Column(Text, nullable=True)

    # default=datetime.now: la hora la pone la APLICACIÓN (misma zona que usa para decir «hoy»);
    # así no depende de la zona horaria del servidor de base de datos.
    created_at = Column(DateTime, default=datetime.now, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)

    paciente = relationship("Paciente")
    evaluacion = relationship("Evaluacion")
    atencion = relationship("Atencion")
    usuario = relationship("Usuario", foreign_keys=[usuario_id])
    responsable = relationship("Usuario", foreign_keys=[responsable_id])

    __table_args__ = (
        Index("ix_controles_paciente_id", "paciente_id"),
        Index("ix_controles_estado_fecha", "estado", "fecha_programada"),
    )
