# Explicabilidad del modelo de ML

Responde la pregunta típica del jurado: **«¿por qué este paciente salió en riesgo alto?»**. En cada evaluación,
el botón **«¿Por qué este resultado?»** muestra cuántos puntos del índice (0–100) sumó o restó cada una de las
9 respuestas del paciente.

## 1. Cómo se calcula

* Método: **TreeSHAP exacto**, calculado por el propio XGBoost con `booster.predict(..., pred_contribs=True)`.
  **No se agregó ninguna librería** (no hace falta instalar `shap`; `requirements.txt` no cambia).
* El modelo parte de un **valor base** (lo que daría sin conocer al paciente; en este modelo ≈ 50) y cada respuesta
  lo empuja hacia arriba o hacia abajo. **Base + suma de empujes = índice final** (la suma es exacta; hay un test
  que lo comprueba contra `predict_proba`).
* XGBoost entrega los empujes en escala log-odds. Para hacerlos legibles se convierten a **puntos del índice**
  repartiendo (índice − base) en proporción a cada contribución: conserva signo y orden, y suma exacta.
* Se calcula **al abrir el panel** a partir de las 9 respuestas guardadas; no escribe nada en la base de datos ni
  vuelve a evaluar al paciente.

## 2. Qué muestra

| Elemento | Significado |
|---|---|
| Frase de resumen | «El índice es 84.0 (punto de partida: 50.0). Lo que más lo elevó: …» |
| Barras rojas / verdes | Respuestas que suben / bajan el índice, ordenadas por peso |
| ⚠ (efecto contraintuitivo) | El modelo empuja al revés de lo esperado clínicamente |
| Aviso de versión | Si la evaluación se guardó con otro modelo, el desglose corresponde al modelo actual |

## 3. Hallazgo importante para la exposición

En el modelo actual (v2.0.0) **«no hace actividad física» baja ligeramente el índice** en la mayoría de combinaciones
(ej.: mismo paciente con actividad física = 1 → índice 78.6; con 0 → 77.0). Es un patrón aprendido de los datos de
entrenamiento (BRFSS 2015, encuesta de autorreporte), probablemente por confusión estadística (p. ej., personas con
problemas de salud que reportan menos o distinta actividad). El sistema **no lo oculta**: lo marca con ⚠ y lo explica.
Si el jurado pregunta, es una limitación real y documentada, no un error de la explicación.

## 4. Límites (decirlos en voz alta)

* Explica **cómo razona el modelo**, no causas médicas. «Tabaquismo +4.1» no significa que dejar de fumar baje 4.1
  puntos.
* El índice no es una probabilidad clínica calibrada (ver `docs/MODEL_CARD.md`).
* Los puntos dependen del paciente: el mismo factor pesa distinto según las otras respuestas (interacciones del árbol).

## 5. API

`GET /api/v1/evaluaciones/{id}/explicacion` (requiere JWT, solo personal de salud)

| Código | Caso |
|---|---|
| 200 | Factores ordenados por peso + resumen + versión del modelo + `coincide_con_guardado` |
| 404 | La evaluación no existe |
| 503 | El modelo cargado no permite calcular contribuciones (no es XGBoost) |

La consulta queda registrada en la bitácora de auditoría (`consultar` · evaluación).

## 6. Archivos

| Capa | Archivo |
|---|---|
| ML | `app/ml/explicador.py` |
| Schemas | `app/schemas/explicabilidad.py` |
| Service | `app/services/explicabilidad_service.py` |
| Endpoint | `app/api/v1/evaluaciones.py` (nueva ruta `/{id}/explicacion`) |
| Auditoría | `app/middleware/auditoria.py` (una línea en el catálogo) |
| Tests | `app/tests/test_explicabilidad.py` (19), `frontend/tests/explicabilidad.test.mjs` |
| Frontend | `components/triaje/PanelExplicabilidad.jsx`, `utils/explicabilidad.js`, `services/evaluaciones.js` |
