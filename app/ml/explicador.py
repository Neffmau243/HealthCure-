"""
explicador.py — EXPLICABILIDAD DEL MODELO (por qué salió este índice)

Responde la pregunta «¿por qué dio riesgo alto?» para UNA evaluación.

¿Cómo?  Con valores SHAP exactos de árboles (TreeSHAP). XGBoost ya los calcula
de forma nativa con `booster.predict(..., pred_contribs=True)`, así que NO se
necesita instalar la librería `shap`.

Cómo se lee:
  * El modelo parte de un valor base (lo que daría «sin saber nada del paciente»).
  * Cada respuesta del paciente empuja el índice hacia arriba o hacia abajo.
  * Base + suma de empujes = índice final (la suma es exacta, no aproximada).

Detalle técnico: XGBoost entrega las contribuciones en escala log-odds. Para que
sean legibles las convertimos a «puntos del índice (0–100)» repartiendo la
diferencia (índice − base) proporcionalmente a cada contribución. Así los puntos
suman exactamente esa diferencia y conservan el signo y el orden de importancia.

Límites (importante decirlos en la exposición):
  * Describe cómo razona EL MODELO, no causas médicas. «Fumar subió 3 puntos»
    significa que en los datos de entrenamiento (BRFSS 2015) fumar se asocia con
    más casos, no que dejarlo baje el riesgo esa cantidad.
  * El índice no es una probabilidad clínica calibrada (ver docs/MODEL_CARD.md).
"""
import math
from typing import Dict, List

import pandas as pd

from app.exceptions.ml_exceptions import MLException
from app.ml.model_loader import load_model
from app.ml.preprocessor import FEATURE_COLUMNS, mapear_edad_cdc, preprocess

UMBRAL_NEUTRO = 0.05  # puntos; por debajo se considera «sin efecto»

ETIQUETAS = {
    "edad": "Edad",
    "presion_alta": "Presión arterial alta",
    "colesterol_alto": "Colesterol alto",
    "tabaquismo": "Tabaquismo",
    "actividad_fisica": "Actividad física",
    "antecedente_acv": "Antecedente de ACV",
    "diabetes": "Diabetes",
    "salud_general": "Salud general percibida",
    "dificultad_para_caminar": "Dificultad para caminar",
}

_GRUPOS_EDAD = {
    1: "18–24", 2: "25–29", 3: "30–34", 4: "35–39", 5: "40–44", 6: "45–49", 7: "50–54",
    8: "55–59", 9: "60–64", 10: "65–69", 11: "70–74", 12: "75–79", 13: "80 o más",
}
_SALUD = {1: "Excelente", 2: "Muy buena", 3: "Buena", 4: "Regular", 5: "Mala"}


# Variables binarias: valor que clínicamente se espera que SUBA el riesgo (1 = Sí, salvo actividad física).
_VALOR_DE_RIESGO = {
    "presion_alta": 1, "colesterol_alto": 1, "tabaquismo": 1, "actividad_fisica": 0,
    "antecedente_acv": 1, "diabetes": 1, "dificultad_para_caminar": 1,
}


def direccion_esperada(variable: str, data: Dict):
    """
    Dirección que la clínica espera para esa respuesta: "sube", "baja" o None si no hay
    una expectativa clara (edad/salud intermedias). Sirve para marcar los efectos del
    modelo que van «al revés» de lo esperado.
    """
    valor = int(data[variable])
    if variable in _VALOR_DE_RIESGO:
        return "sube" if valor == _VALOR_DE_RIESGO[variable] else "baja"
    if variable == "salud_general":
        return "sube" if valor >= 4 else "baja" if valor <= 2 else None
    if variable == "edad":
        grupo = mapear_edad_cdc(valor)
        return "sube" if grupo >= 9 else "baja" if grupo <= 5 else None
    return None


class ExplicabilidadNoDisponible(MLException):
    """El modelo cargado no permite calcular contribuciones (no es un XGBoost)."""


def _sigmoide(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def texto_valor(variable: str, data: Dict) -> str:
    """Valor legible de la respuesta del paciente («67 años (grupo 65–69)», «Sí», «Regular»)."""
    valor = data[variable]
    if variable == "edad":
        return f"{valor} años (grupo {_GRUPOS_EDAD[mapear_edad_cdc(valor)]})"
    if variable == "salud_general":
        return _SALUD.get(int(valor), str(valor))
    return "Sí" if int(valor) == 1 else "No"


def _contribuciones(df: pd.DataFrame) -> tuple[List[float], float]:
    """(contribución log-odds de cada variable en el orden de FEATURE_COLUMNS, sesgo)."""
    modelo = load_model()
    try:
        import xgboost as xgb
        booster = modelo.get_booster()
        crudas = booster.predict(xgb.DMatrix(df, feature_names=list(df.columns)), pred_contribs=True)[0]
    except Exception as e:  # modelo no-XGBoost, versión incompatible, etc.
        raise ExplicabilidadNoDisponible(f"El modelo cargado no permite explicar el resultado: {e}")
    return [float(x) for x in crudas[:-1]], float(crudas[-1])


def explicar(data: Dict) -> Dict:
    """
    Explica una evaluación a partir de sus 9 respuestas (mismo diccionario que recibe
    `predict`). Devuelve el índice, el valor base y los factores ordenados por peso.
    """
    df = preprocess(data)
    contribs, sesgo = _contribuciones(df)
    suma = sum(contribs)
    base = _sigmoide(sesgo)
    indice = _sigmoide(sesgo + suma)
    diferencia = indice - base

    # Puntos del índice (0-100): reparto proporcional de (índice - base).
    escala = (diferencia / suma) * 100 if abs(suma) > 1e-12 else 0.0
    factores = []
    for variable, c in zip(FEATURE_COLUMNS, contribs):
        puntos = c * escala
        factores.append({
            "variable": variable,
            "etiqueta": ETIQUETAS[variable],
            "valor_texto": texto_valor(variable, data),
            "contribucion_logit": round(c, 6),
            "puntos": round(puntos, 2),
            "efecto": "sube" if puntos > UMBRAL_NEUTRO else "baja" if puntos < -UMBRAL_NEUTRO else "neutro",
        })
        esperado = direccion_esperada(variable, data)
        efecto = factores[-1]["efecto"]
        # «Contraintuitivo»: el modelo empuja en sentido contrario a lo que se espera clínicamente.
        factores[-1]["contraintuitivo"] = bool(esperado and efecto != "neutro" and efecto != esperado)
    total_abs = sum(abs(f["puntos"]) for f in factores)
    for f in factores:
        f["peso_relativo"] = round(abs(f["puntos"]) / total_abs * 100, 1) if total_abs else 0.0
    factores.sort(key=lambda f: (-abs(f["puntos"]), f["variable"]))

    return {
        "indice": round(indice * 100, 2),
        "base": round(base * 100, 2),
        "indice_exacto": indice,
        "factores": factores,
    }
