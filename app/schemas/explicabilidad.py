"""
explicabilidad.py — SCHEMAS DE LA EXPLICACIÓN DEL MODELO (solo lectura)
"""
from typing import Literal, Optional

from pydantic import BaseModel


class FactorExplicacion(BaseModel):
    variable: str
    etiqueta: str
    valor_texto: str              # lo que respondió el paciente, legible
    contribucion_logit: float     # salida cruda de TreeSHAP (log-odds)
    puntos: float                 # empuje en puntos del índice (0-100); suma = indice - base
    efecto: Literal["sube", "baja", "neutro"]
    peso_relativo: float          # % del empuje total (suma de |puntos|)
    contraintuitivo: bool = False  # el modelo empuja al revés de lo esperado clínicamente


class ExplicacionEvaluacion(BaseModel):
    evaluacion_id: int
    indice: float                 # 0-100, el que ve el profesional
    base: float                   # índice «sin conocer al paciente»
    factores: list[FactorExplicacion]
    resumen: str                  # frase lista para mostrar
    modelo_version_guardada: Optional[str] = None
    modelo_version_actual: Optional[str] = None
    coincide_con_guardado: bool   # False si el modelo cambió desde que se guardó la evaluación
    metodo: str = "TreeSHAP exacto de XGBoost (pred_contribs)"
    advertencia: str = (
        "Describe cómo razona el modelo con los datos de entrenamiento; no demuestra causas médicas "
        "ni calcula cuánto bajaría el riesgo al cambiar un hábito. El índice no es una probabilidad clínica."
    )
