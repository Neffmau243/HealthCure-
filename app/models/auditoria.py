"""
auditoria.py — MODELO: BITÁCORA DE AUDITORÍA

Cada fila es un hecho que ocurrió en el sistema: quién (usuario), qué hizo
(accion), sobre qué (modulo/entidad/entidad_id), cuándo (fecha), desde dónde
(ip, user_agent) y si salió bien (exito, codigo_estado).

Es una tabla de SOLO AGREGAR: la aplicación nunca actualiza ni borra filas.

Integridad (cadena de hash): cada fila guarda `hash_previo` (el hash de la fila
anterior) y su propio `hash` (SHA-256 de sus datos + hash_previo). Si alguien
modifica o borra una fila directamente en la base de datos, la cadena se rompe y
el endpoint /auditoria/verificar lo detecta.

NUNCA se guardan contraseñas, tokens ni el cuerpo de las peticiones. Sobre los
pacientes solo se guarda su id, no sus datos personales.
"""
from sqlalchemy import BigInteger, Boolean, Column, DateTime, Index, Integer, String, Text

from app.core.database import Base

ACCIONES = (
    "login", "login_fallido", "crear", "editar", "activar", "desactivar",
    "consultar", "descargar", "exportar", "verificar",
)


class Auditoria(Base):
    __tablename__ = "auditoria"

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    fecha = Column(DateTime, nullable=False)

    # Quién. Se guarda una copia del nombre y rol para que el registro siga siendo
    # legible aunque luego se cambie o desactive al usuario. Sin FK a propósito.
    usuario_id = Column(BigInteger, nullable=True)
    usuario = Column(String(150), nullable=True)
    rol = Column(String(20), nullable=True)

    # Qué
    accion = Column(String(20), nullable=False)
    modulo = Column(String(30), nullable=False)
    entidad = Column(String(30), nullable=True)
    entidad_id = Column(BigInteger, nullable=True)
    descripcion = Column(String(255), nullable=False)

    # Cómo
    metodo = Column(String(10), nullable=False)
    ruta = Column(String(255), nullable=False)
    codigo_estado = Column(Integer, nullable=False)
    exito = Column(Boolean, nullable=False, default=True)

    # Desde dónde
    ip = Column(String(45), nullable=True)
    user_agent = Column(String(255), nullable=True)

    detalle = Column(Text, nullable=True)       # JSON con datos extra (p. ej. filtros de una exportación)

    # Integridad
    hash_previo = Column(String(64), nullable=True)
    hash = Column(String(64), nullable=False)

    __table_args__ = (
        Index("ix_auditoria_fecha", "fecha"),
        Index("ix_auditoria_usuario_id", "usuario_id"),
        Index("ix_auditoria_modulo_accion", "modulo", "accion"),
        Index("ix_auditoria_entidad", "entidad", "entidad_id"),
    )
