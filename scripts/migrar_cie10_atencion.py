"""Añade la columna cie10 a atenciones sin tocar los registros antiguos.

Ejecutar desde la raíz: python -m scripts.migrar_cie10_atencion
"""
from sqlalchemy import create_engine, inspect, text
from app.core.config import get_settings

COLUMNA = "cie10"
TIPO = "VARCHAR(10) NULL"


def migrar(engine):
    with engine.begin() as conexion:
        existentes = {c["name"] for c in inspect(conexion).get_columns("atenciones")}
        if COLUMNA not in existentes:
            conexion.execute(text(f"ALTER TABLE atenciones ADD COLUMN {COLUMNA} {TIPO}"))
            print(f"Columna añadida: {COLUMNA}")
        else:
            print(f"La columna {COLUMNA} ya existe; no se modifica.")
    print("Migración 003 lista. Los registros previos conservan NULL en cie10.")


if __name__ == "__main__":
    motor = create_engine(get_settings().DATABASE_URL, echo=False)
    try:
        migrar(motor)
    finally:
        motor.dispose()
