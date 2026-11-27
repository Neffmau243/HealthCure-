"""
explicabilidad_service.py — SERVICE: POR QUÉ SALIÓ ESTE ÍNDICE

Reconstruye las 9 respuestas guardadas de una evaluación, pide al explicador los
aportes de cada una y arma una frase de resumen. No guarda nada en la base.
"""
from typing import Optional

from sqlalchemy.orm import Session

from app.ml.explicador import explicar
from app.ml.metadata import get_model_version
from app.repositories.evaluacion_repository import EvaluacionRepository

TOLERANCIA_INDICE = 0.1  # puntos de índice; más allá se considera que el modelo cambió


def _lista(etiquetas: list[str]) -> str:
    if len(etiquetas) <= 1:
        return "".join(etiquetas)
    return ", ".join(etiquetas[:-1]) + " y " + etiquetas[-1]


def armar_resumen(indice: float, base: float, factores: list[dict]) -> str:
    nombre = lambda f: f"{f['etiqueta'].lower()} ({f['valor_texto'].lower()})"
    suben = [nombre(f) for f in factores if f["efecto"] == "sube"][:3]
    bajan = [nombre(f) for f in factores if f["efecto"] == "baja"][:2]
    partes = [f"El índice es {indice:.1f} (punto de partida del modelo: {base:.1f})."]
    if suben:
        partes.append(f"Lo que más lo elevó: {_lista(suben)}.")
    if bajan:
        partes.append(f"Lo que más lo redujo: {_lista(bajan)}.")
    if not suben and not bajan:
        partes.append("Ninguna respuesta lo movió de forma relevante.")
    raros = [nombre(f) for f in factores if f.get("contraintuitivo")]
    if raros:
        partes.append(
            f"Ojo: {_lista(raros)} {'va' if len(raros) == 1 else 'van'} en sentido contrario a lo esperado clínicamente; "
            "es un patrón de los datos de entrenamiento, no una indicación médica."
        )
    return " ".join(partes)


class ExplicabilidadService:
    def __init__(self, db: Session):
        self.repo = EvaluacionRepository(db)

    def explicar_evaluacion(self, evaluacion_id: int) -> Optional[dict]:
        ev = self.repo.get_by_id(evaluacion_id)
        if not ev:
            return None
        respuestas = {
            "edad": ev.edad,
            "presion_alta": int(ev.presion_alta), "colesterol_alto": int(ev.colesterol_alto),
            "tabaquismo": int(ev.tabaquismo), "actividad_fisica": int(ev.actividad_fisica),
            "antecedente_acv": int(ev.antecedente_acv), "diabetes": int(ev.diabetes),
            "salud_general": ev.salud_general, "dificultad_para_caminar": int(ev.dificultad_para_caminar),
        }
        e = explicar(respuestas)
        guardado = float(ev.probabilidad) * 100
        return {
            "evaluacion_id": ev.id,
            "indice": e["indice"],
            "base": e["base"],
            "factores": e["factores"],
            "resumen": armar_resumen(e["indice"], e["base"], e["factores"]),
            "modelo_version_guardada": ev.modelo_version,
            "modelo_version_actual": get_model_version(),
            "coincide_con_guardado": abs(e["indice"] - guardado) <= TOLERANCIA_INDICE,
        }
