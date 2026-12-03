# Seguimiento y continuidad del cuidado

Módulo que cierra el ciclo clínico: **evaluar → atender → programar control → ver quién se atrasó → ver si mejoró**.
Antes de este módulo el sistema registraba evaluaciones y atenciones, pero nadie sabía a qué paciente de
riesgo alto había que volver a llamar.

> Las bandas (bajo / moderado / alto) son las del modelo de ML. El índice (0–100) ordena el riesgo; **no es la
> probabilidad de tener una enfermedad**.

## 1. Qué hace

| Función | Descripción |
|---|---|
| **Controles programados** | Se agenda una revisión (fecha, motivo, responsable). Estados: pendiente, realizado, cancelado. *Vencido* no se guarda: se calcula (pendiente con fecha pasada). |
| **Plazo sugerido** | El sistema propone la fecha según la última banda: **alto 7 días, moderado 30, bajo 90** (sin evaluación: 30). El profesional puede cambiarlo. |
| **Cola de prioridad** | Controles pendientes ordenados por urgencia: vencidos → hoy → esta semana → próximos. A igual categoría, primero la banda más alta. |
| **Sin seguimiento (brechas)** | Pacientes cuya última evaluación es de banda alta y no tienen ningún control pendiente. |
| **Deterioro** | Evaluación que sube de banda o aumenta el índice **10 puntos o más** respecto a la anterior del mismo paciente. |
| **Evolución del paciente** | Gráfico del índice por evaluación, tendencia (mejora / estable / empeora) y línea de tiempo de evaluaciones, atenciones y controles. |
| **Indicadores** | Cumplimiento, atraso promedio, pendientes, vencidos, brechas y deterioros. |

## 2. Reglas de negocio

- **Prioridad** de la cola = base por categoría (vencido 3000 + 10 por día de atraso hasta 60; hoy 2000; semana 1000; próximo 0) + peso por banda (alto 300, moderado 150, bajo 0).
- **Tendencia**: se comparan las dos últimas evaluaciones. *Empeora* si sube de banda o el índice aumenta 5 puntos o más; *mejora* si baja de banda o disminuye 5 puntos o más; si no, *estable*. Con una sola evaluación: *sin tendencia*.
- **Cumplimiento** = controles realizados ÷ controles exigibles (fecha ya cumplida, no cancelados) del periodo.
- **Validaciones al programar**: paciente existente y activo; fecha no anterior a hoy ni a más de 2 años; evaluación y atención deben pertenecer al paciente; responsable activo; no se permiten dos controles pendientes el mismo día para un paciente.
- Un control solo se puede **completar, cancelar o reprogramar** mientras esté pendiente (si no, error 409). Cancelar exige motivo.

## 3. Arquitectura (capas)

```
Router (app/api/v1/seguimiento.py)
  → Service (app/services/seguimiento_service.py)   reglas: plazos, prioridad, tendencia, indicadores
    → Repository (app/repositories/control_repository.py)   consultas SQL
      → Model (app/models/control.py) + Schemas (app/schemas/seguimiento.py)
```

- La **evaluación vigente** de un paciente es la de mayor id.
- El **deterioro** se calcula en SQL con la función de ventana `LAG` (MySQL 8+, MariaDB 10.2+, SQLite 3.25+), comparando cada evaluación con la anterior del mismo paciente.
- Los **indicadores** usan agregados `COUNT` en SQL.

## 4. Base de datos

Tabla nueva `controles` (migración `app/resources/migrations/005_controles.sql`, también incluida en `schema.sql`).

| Columna | Tipo | Nota |
|---|---|---|
| id | BIGINT PK | |
| paciente_id | BIGINT FK | obligatorio |
| evaluacion_id / atencion_id | BIGINT FK | opcionales |
| usuario_id | BIGINT FK | quien lo programó |
| responsable_id | BIGINT FK | por defecto, quien lo programó |
| fecha_programada | DATE | |
| motivo | VARCHAR(200) | |
| banda_origen | VARCHAR(10) | banda vigente al programar |
| estado | VARCHAR(15) | pendiente / realizado / cancelado |
| fecha_realizada, nota_cierre | DATETIME, TEXT | al cerrar |
| created_at, updated_at | DATETIME | |

Índices: `ix_controles_paciente_id` y `ix_controles_estado_fecha (estado, fecha_programada)`.

## 5. API (`/api/v1/seguimiento`, requiere JWT)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/sugerencia?paciente_id=` | Fecha y motivo propuestos según la banda |
| POST | `/controles` | Programar un control (400 si no cumple las validaciones) |
| GET | `/controles` | Listado (`estado`, `paciente_id`, `limit`, `offset`) |
| PATCH | `/controles/{id}/completar` | Marcar realizado (nota opcional) |
| PATCH | `/controles/{id}/cancelar` | Cancelar (motivo obligatorio) |
| PATCH | `/controles/{id}/reprogramar` | Cambiar fecha y/o motivo |
| GET | `/cola` | Cola de prioridad (`categoria`, `distrito_id`, `responsable_id`, `q`, paginación) |
| GET | `/brechas` | Banda alta sin control pendiente |
| GET | `/deterioro?dias=` | Pacientes que empeoraron (30, 90, 180, 365) |
| GET | `/pacientes/{id}/evolucion` | Serie del índice, tendencia y línea de tiempo |
| GET | `/indicadores?dias=` | Cumplimiento y pendientes (30, 90, 180, 365) |

Códigos: 400 validación, 404 no encontrado, 409 estado inválido, 422 formato.

## 6. Pantallas

- **Seguimiento** (`/dashboard/seguimiento`, menú *Atención clínica*, paso 4): indicadores, pestañas *Cola de prioridad*, *Sin seguimiento* y *Deterioro*, y acciones por fila (realizado, reprogramar, cancelar, ver evolución, programar).
- **Evolución del paciente**: ventana con tendencia, gráfico y línea de tiempo; se abre desde Seguimiento y desde *Historias Clínicas* (botón «Evolución y seguimiento»).
- **Inicio**: panel con controles vencidos, de hoy y pacientes de alto riesgo sin control.

## 7. Pruebas

- Backend: `python -m pytest app/tests/test_seguimiento.py` (43 pruebas: plazos, validaciones, estados, orden de la cola, brechas, deterioro, evolución, indicadores, autenticación).
- Frontend: `npm test` (funciones puras de `src/utils/seguimiento.js`).

## 8. Flujo para la demostración

1. Registrar un paciente y hacer su triaje (banda alta).
2. En **Seguimiento → Sin seguimiento** aparece como brecha → **Programar** (el sistema sugiere 7 días).
3. Aparece en la **Cola de prioridad**; marcarlo como realizado o reprogramarlo.
4. Hacer una nueva evaluación con peor resultado → aparece en **Deterioro**.
5. Abrir **Evolución** para ver el gráfico y la línea de tiempo; revisar el **cumplimiento** en los indicadores.
