# HealthCure — CardioPredict

Sistema web de triaje cardíaco con **predicción automática usando Machine Learning** y **triaje clínico determinista** que traduce los resultados del modelo en instrucciones accionables para médicos y enfermeros.

> 🩺 **Lo que hace:** Un médico/técnico de salud ingresa los datos de un paciente → el sistema predice el **riesgo cardíaco** con ML (Random Forest/XGBoost) → y genera automáticamente un **triaje clínico** con nivel de alerta, código de color, factores de riesgo/protectores y recomendaciones médicas.

```
Paciente → Datos clínicos → Modelo ML → Probabilidad + Clasificación → TRIAJE CLÍNICO
```

---

## 🚀 Levantar el proyecto (1 comando, 1 puerto)

**1) Todo en un solo puerto — desde la raíz del repo:**

```bash
python -m uvicorn main:app --reload --port 8000
```

→ **App en <http://localhost:8000>** · API en `/api/v1` · Swagger en <http://localhost:8000/docs>

El backend sirve la interfaz React ya compilada (`frontend/dist`) desde el mismo
puerto: no hay que levantar un segundo servidor. Si cambias algo del frontend,
reconstruye:

```bash
cd frontend && npm install && npm run build
```

> **Nota Windows:** usa siempre `python -m uvicorn` y no el comando `uvicorn`:
> el `uvicorn.exe` que instala pip puede quedar bloqueado por el Control
> inteligente de aplicaciones (Smart App Control) con el error
> _«Una directiva de Control de aplicaciones bloqueó este archivo»_.

**2) Opcional — modo desarrollo del frontend (recarga instantánea), en otra terminal:**

```bash
cd frontend && npm run dev
```

→ App en <http://localhost:5173>. Es el mismo frontend sin compilar: las llamadas a
`/api/*` se redirigen al backend del 8000 (proxy de Vite). Úsalo solo si estás
tocando el frontend y quieres ver los cambios al instante.

> **Requisito:** crea la base de datos `healthcure_db` en MySQL y pon tus credenciales en `.env` antes del primer arranque (ver [Instalación](#-instalación)). El backend siembra solo los datos y usuarios de prueba la primera vez que se levanta.

---

## 🔑 Credenciales de prueba (seed automático)

Al levantar el backend con la BD vacía se crean estas cuentas:

| Rol | Email | Password |
|-----|-------|----------|
| Admin | `admin@healthcure.com` | `admin123` |
| Médico | `dr.garcia@healthcure.com` | `doctor123` |
| Enfermera | `ana.martinez@healthcure.com` | `enfermera123` |

> ⚠️ Son cuentas de **demostración**: cámbialas (o desactívalas) antes de presentar con datos reales. El servidor lo avisa en el log al arrancar. Ver [`docs/PERMISOS.md`](docs/PERMISOS.md).

> El frontend **ya está integrado con la API**: el login llama a `POST /api/v1/auth/login` y
> guarda el JWT. Estas son las cuentas con las que puedes entrar. El backend debe estar
> corriendo en `http://localhost:8000` (el frontend apunta ahí por defecto y se puede cambiar
> con `VITE_API_URL`). Detalle de la integración en
> [`docs/MAPEO_RUTAS_FRONT_BACK.md`](docs/MAPEO_RUTAS_FRONT_BACK.md).

---

## ✨ Qué hay ahora mismo

| Feature | Estado |
|---------|--------|
| Predicción ML (probabilidad + clasificación) | ✅ Funcionando |
| **Triaje Clínico Automático** | ✅ **Implementado** |
| Endpoints REST (FastAPI + Swagger) | ✅ Funcionando |
| Autenticación JWT + roles (admin/usuario) con separación de funciones | ✅ Funcionando |
| Gestión de pacientes | ✅ Funcionando |
| Atenciones del consultorio (diagnóstico/tratamiento) | ✅ Implementado |
| Catálogos (distritos/localidades) | ✅ Funcionando |
| Admin (gestión de usuarios + catálogos) | ✅ Funcionando |
| **Frontend React integrado con la API** | ✅ **Funcionando** |
| Tests (pytest, SQLite en memoria) | ✅ Cubiertos |
| Figuras de evaluación del modelo (`scripts/generar_figuras.py`) | ✅ Incluidas |
| Ficha del modelo / Model Card | ✅ Incluida |
| Migraciones SQL | ✅ Incluidas |
| Postman collection | ✅ Incluido |
| Entrenamiento de modelo | ✅ Script incluido |

---

## 🏗️ Arquitectura del Backend

```
app/
├── models/          → Entidades SQLAlchemy (tablas MySQL)
├── schemas/         → DTOs de entrada/salida (Pydantic v2)
├── repositories/    → Acceso a la base de datos
├── mappers/         → Traductor entre capas
├── ml/              → Modelo ML (predictor + clasificador)
├── services/        → Lógica de negocio
│   ├── evaluacion_service.py        → Orquesta evaluaciones
│   └── evaluacion_triaje_service.py → ★ Motor de triaje clínico ★
├── api/             → Endpoints HTTP (FastAPI)
├── core/            → Configuración y base de datos
├── exceptions/      → Excepciones personalizadas
├── resources/       → Modelo .joblib, SQL, CSV, migraciones
│   └── migrations/
│       └── 001_triaje_clinico.sql
└── tests/           → Tests con SQLite en memoria
```

### Capas (de afuera hacia adentro)

```
API Controller → Service → Repository → MySQL
                    ↓
                 Mapper ↔ ML Predictor
                    ↓
              Triaje Clínico (determinista)
```

---

## 🛠️ Stack Tecnológico

| Componente | Tecnología |
|------------|-----------|
| Backend | Python 3.10+ + **FastAPI** |
| Base de datos | MySQL 8.0+ |
| ORM | SQLAlchemy |
| Validación | Pydantic v2 |
| Autenticación | JWT (python-jose) |
| Contraseñas | bcrypt (passlib) |
| ML | XGBoost (comparado con Random Forest) — scikit-learn |
| Tests | pytest + httpx |
| Documentación API | Swagger UI automático |

---

## 🚀 Instalación

### 1. Clonar el repositorio

```bash
git clone https://github.com/Neffmau243/HealthCure-.git
cd HealthCure-
```

### 2. Crear entorno virtual

```bash
python -m venv venv

# Windows:
venv\Scripts\activate

# Linux/Mac:
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt   # pytest + httpx + matplotlib (figuras del modelo)
```

### 4. Configurar base de datos

```sql
CREATE DATABASE healthcure_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
```

Ejecutar el script SQL:

```bash
mysql -u root -p healthcure_db < app/resources/schema.sql
```

> **Si tu BD ya existe** (creada con schema.sql anterior), aplica las migraciones **en orden**:
> ```bash
> mysql -u root -p healthcure_db < app/resources/migrations/001_triaje_clinico.sql
> mysql -u root -p healthcure_db < app/resources/migrations/002_atenciones.sql
> mysql -u root -p healthcure_db < app/resources/migrations/003_contexto_atencion.sql
> mysql -u root -p healthcure_db < app/resources/migrations/004_alertas_clinicas.sql
> mysql -u root -p healthcure_db < app/resources/migrations/005_controles.sql
> mysql -u root -p healthcure_db < app/resources/migrations/006_auditoria.sql
> mysql -u root -p healthcure_db < app/resources/migrations/007_cie10_atencion.sql
> mysql -u root -p healthcure_db < app/resources/migrations/008_categoria_paciente.sql
> mysql -u root -p healthcure_db < app/resources/migrations/009_lugar_atencion.sql
> ```

### 5. Configurar variables de entorno

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=tu_password_aqui
DB_NAME=healthcure_db
JWT_SECRET_KEY=cambia-esta-clave-super-secreta
DEBUG=True
```

### 6. Compilar el frontend (una sola vez)

```bash
cd frontend && npm install && npm run build && cd ..
```

Genera `frontend/dist`, que el backend sirve en el mismo puerto. Repítelo cada
vez que cambies algo del frontend.

### 7. Levantar el servidor

```bash
python -m uvicorn main:app --reload --port 8000
```

### 8. Verificar

- **http://localhost:8000** → interfaz del sistema (login)
- **http://localhost:8000/docs** → Swagger UI con todos los endpoints

### 9. Correr los tests

```bash
python -m pytest app/tests -v
```

Los tests usan **SQLite en memoria** — no necesitan MySQL levantado.

---

## 📡 Endpoints Disponibles

### Auth (login público; registro deshabilitado por defecto)

| Método | Ruta | Descripción |
|--------|------|-------------|
| POST | `/api/v1/auth/register` | Registro público (**apagado por defecto**: `REGISTRO_PUBLICO=false` → 403; si se enciende, SIEMPRE rol `usuario`) |
| POST | `/api/v1/auth/login` | Login → token JWT (429 tras 5 intentos fallidos seguidos por IP + correo) |
| GET | `/api/v1/auth/me` | Datos del usuario autenticado |

### Pacientes (requiere JWT)

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/v1/pacientes/` | Listar todos |
| GET | `/api/v1/pacientes/search?documento=1234` | Buscar por documento |
| GET | `/api/v1/pacientes/{id}` | Obtener por ID |
| POST | `/api/v1/pacientes/` | Registrar paciente nuevo |
| PUT | `/api/v1/pacientes/{id}` | Actualizar datos |

### Evaluaciones Cardíacas (requiere JWT)

| Método | Ruta | Descripción |
|--------|------|-------------|
| **POST** | `/api/v1/evaluaciones/` | **Crear evaluación + predicción ML + TRIAJE CLÍNICO** |
| GET | `/api/v1/evaluaciones/` | Listar todas (paginado) |
| GET | `/api/v1/evaluaciones/{id}` | Ver una evaluación |
| GET | `/api/v1/evaluaciones/{id}/explicacion` | Por qué salió ese índice: aporte de cada respuesta (TreeSHAP exacto de XGBoost, sin librerías nuevas). Ver [`docs/EXPLICABILIDAD.md`](docs/EXPLICABILIDAD.md) |
| GET | `/api/v1/evaluaciones/by-paciente/{id}` | Historial de un paciente |
| GET | `/api/v1/evaluaciones/resumen` | Conteos exactos para el dashboard (total, hoy, por nivel y pacientes ya triados hoy) |

### Atenciones del Consultorio (requiere JWT)

Registra el acto médico: diagnóstico, tratamiento e indicaciones, con trazabilidad del
profesional que atendió y vínculo opcional a la evaluación que lo originó.

| Método | Ruta | Descripción |
|--------|------|-------------|
| POST | `/api/v1/atenciones/` | Registrar atención (diagnóstico/tratamiento) |
| GET | `/api/v1/atenciones/` | Listar todas (paginado) |
| GET | `/api/v1/atenciones/by-paciente/{id}` | Historial de atenciones del paciente |
| GET | `/api/v1/atenciones/{id}` | Ver una atención |

### Reportes y análisis (requiere JWT)

Agregados calculados en SQL (GROUP BY / COUNT) sobre `evaluaciones`. Las bandas son las del modelo
(bajo / moderado / alto); el índice no es una probabilidad de enfermedad.

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/v1/reportes/dashboard?dias=30` | KPIs, serie diaria, distribución por banda, distritos, factores y grupos de edad (`dias`: 7, 14, 30, 90, 180, 365) |
| GET | `/api/v1/reportes/evaluaciones` | Tabla paginada con filtros `desde`, `hasta`, `clasificacion`, `distrito_id`, `q`, `limit`, `offset` |
| GET | `/api/v1/reportes/evaluaciones/export` | CSV de las evaluaciones filtradas (**solo admin**, sin nombres ni documentos; el detalle `reportes/evaluaciones` con nombres es solo del personal de salud) |

### Seguimiento y continuidad del cuidado (requiere JWT)

Controles programados, cola de prioridad, pacientes sin seguimiento, deterioro entre evaluaciones y
evolución del paciente. Detalle en [`docs/SEGUIMIENTO.md`](docs/SEGUIMIENTO.md). Requiere la migración
`app/resources/migrations/005_controles.sql`.

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/v1/seguimiento/sugerencia?paciente_id=` | Fecha sugerida según la banda del modelo |
| POST / GET | `/api/v1/seguimiento/controles` | Programar y listar controles |
| PATCH | `/api/v1/seguimiento/controles/{id}/completar` · `/cancelar` · `/reprogramar` | Cambiar el estado de un control |
| GET | `/api/v1/seguimiento/cola` | Cola de prioridad (vencidos, hoy, semana, próximos) |
| GET | `/api/v1/seguimiento/brechas` | Banda alta sin control pendiente |
| GET | `/api/v1/seguimiento/deterioro?dias=` | Pacientes que subieron de banda o de índice |
| GET | `/api/v1/seguimiento/pacientes/{id}/evolucion` | Serie del índice y línea de tiempo |
| GET | `/api/v1/seguimiento/indicadores?dias=` | Cumplimiento, atrasos y pendientes |

### Auditoría y trazabilidad (solo ADMIN)

Bitácora de quién inició sesión, consultó, creó, editó, descargó o exportó, con cadena de hashes para detectar
manipulaciones. Detalle en [`docs/AUDITORIA.md`](docs/AUDITORIA.md). Requiere la migración
`app/resources/migrations/006_auditoria.sql`.

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/v1/auditoria/eventos` | Bitácora paginada y filtrable |
| GET | `/api/v1/auditoria/resumen?dias=` | KPIs y series para los gráficos |
| GET | `/api/v1/auditoria/verificar` | Verifica la integridad de la cadena de hashes |
| GET | `/api/v1/auditoria/export` | CSV con los filtros aplicados |

### Catálogos (requiere JWT)

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/v1/catalogos/distritos` | Distritos activos |
| GET | `/api/v1/catalogos/localidades?distrito_id=1` | Localidades activas |
| GET | `/api/v1/catalogos/cie10?q=hipertensión` | Búsqueda de códigos CIE-10 para el diagnóstico (acepta términos en español, devuelve **descripciones en inglés**; solo viaja el término, nunca datos del paciente) |

### Admin (requiere JWT + rol admin)

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET/POST | `/api/v1/admin/usuarios*` | Gestión de usuarios |
| GET/POST | `/api/v1/admin/distritos*` | Gestión de distritos |
| GET/POST | `/api/v1/admin/localidades*` | Gestión de localidades |

> **Separación de funciones:** las rutas de pacientes, evaluaciones, atenciones, seguimiento y revisión clínica son **solo del personal de salud**; el admin recibe 403 (ver [`docs/PERMISOS.md`](docs/PERMISOS.md)). Compartidas: catálogos (lectura), `reportes/dashboard`, `evaluaciones/resumen` y `seguimiento/indicadores`.
>
> **Seguridad admin:** el registro público está apagado y no acepta campo `rol`. Un admin no puede desactivar su propia cuenta ni quitarse el rol. Nadie puede desactivar al último administrador activo.

---

## 🩺 Flujo de Uso Típico

```
1. (Admin) POST /api/v1/admin/usuarios → Crear la cuenta del profesional
2. POST /api/v1/auth/login      → Obtener token JWT
3. GET  /api/v1/catalogos/distritos → Cargar dropdowns
4. POST /api/v1/pacientes/      → Registrar paciente
5. POST /api/v1/evaluaciones/   → Evaluar riesgo + obtener triaje clínico
6. GET  /api/v1/evaluaciones/   → Ver historial
```

---

## 🧪 Datos de Prueba (seed automático)

Al levantar el servidor con la BD vacía se crean, además de las [credenciales de prueba](#-credenciales-de-prueba-seed-automático):

5 distritos, 15 localidades, 5 pacientes de ejemplo y 3 evaluaciones de prueba.

---

## 📋 Ejemplo de Evaluación + Triaje Clínico

### Request

```json
POST /api/v1/evaluaciones/
{
    "paciente_id": 1,
    "edad": 55,
    "presion_alta": true,
    "colesterol_alto": true,
    "tabaquismo": false,
    "actividad_fisica": true,
    "antecedente_acv": false,
    "diabetes": true,
    "salud_general": 3,
    "dificultad_para_caminar": false
}
```

### Response (201 Created)

```json
{
    "id": 8,
    "paciente_id": 1,
    "usuario_id": 2,
    "edad": 55,
    "presion_alta": true,
    "colesterol_alto": true,
    "tabaquismo": false,
    "actividad_fisica": true,
    "antecedente_acv": false,
    "diabetes": true,
    "salud_general": 3,
    "dificultad_para_caminar": false,
    "probabilidad": 0.51315,
    "clasificacion": "moderado",
    "modelo_version": "2.0.0",
    "triaje_clinico": {
        "nivel_alerta": "RIESGO MODERADO - SEGUIMIENTO PREVENTIVO",
        "codigo_color": "amarillo",
        "accion_sugerida": "Programar consulta médica de control en los próximos 15 a 30 días.",
        "factores_riesgo_detectados": [
            "Hipertensión Arterial",
            "Dislipidemia (Colesterol Alto)",
            "Diabetes Mellitus"
        ],
        "factores_protectores": [
            "Realiza Actividad Física Regular",
            "No Fumador"
        ],
        "recomendaciones_medicas": [
            "Solicitar perfil lipídico y examen de glucosa en ayunas.",
            "Monitoreo ambulatorio de presión arterial durante 1 semana.",
            "Reforzar cambios en el estilo de vida (dieta cardioprotectora)."
        ]
    },
    "created_at": "2026-09-05T08:30:13"
}
```

---

## 🎯 Clasificación de Riesgo

| Probabilidad | Clasificación | Nivel de Alerta | Semáforo |
|-------------|---------------|-----------------|----------|
| < 30% | **Bajo** | BAJO RIESGO - CONTROL DE RUTINA | 🟢 Verde |
| 30% - 60% | **Moderado** | RIESGO MODERADO - SEGUIMIENTO PREVENTIVO | 🟡 Amarillo |
| > 60% | **Alto** | ALTA PRIORIDAD - RIESGO ELEVADO | 🔴 Rojo |

---

## 🧠 ¿Qué es el triaje clínico?

Es el **corazón diferenciador** de HealthCure. Mientras el modelo ML dice _"0.459 → moderado"_, el sistema de triaje clínico traduce eso a información que un médico puede usar **inmediatamente**:

- **¿Qué tan rápido actuar?** → `nivel_alerta`
- **Semáforo visual** → `codigo_color` (verde/amarillo/rojo)
- **¿Por qué dio ese riesgo?** → `factores_riesgo_detectados`
- **¿Qué se está haciendo bien?** → `factores_protectores`
- **Próximos pasos clínicos** → `accion_sugerida` + `recomendaciones_medicas`

> **Diseño:** 100% determinista — mismos inputs → mismo triaje. Sin dependencias externas, sin HTML, sin estilos. El texto clínico vive en un solo archivo: `app/services/evaluacion_triaje_service.py`.

---

## 📂 Estructura de un Request de Evaluación

```json
{
    "paciente_id": 1,
    "edad": 55,
    "presion_alta": true,
    "colesterol_alto": true,
    "tabaquismo": false,
    "actividad_fisica": true,
    "antecedente_acv": false,
    "diabetes": true,
    "salud_general": 3,
    "dificultad_para_caminar": false
}
```

---

## 📝 Notas de Desarrollo

- **Dependencias:** `requirements.txt` (producción) y `requirements-dev.txt` (tests). `bcrypt` está fijado a `4.0.1` por compatibilidad con passlib 1.7.4.
- **Dataset:** Heart Disease Health Indicators (CDC/BRFSS 2015, Kaggle)
- **Entrenamiento:** `entrenar_modelo.py` — compara Random Forest vs XGBoost con validación cruzada, optimiza el umbral de F1 y guarda **dos** artefactos: el modelo `app/resources/modelo_cardiaco.joblib` y su ficha técnica `app/resources/modelo_cardiaco_metadata.json` (versión, dataset, hiperparámetros y métricas).
- **Figuras del modelo:** `python scripts/generar_figuras.py` — genera ROC, precision-recall, matriz de confusión, calibración, importancia de variables, barrido de umbral y distribución de riesgo en `docs/figuras/`. No reentrena: carga el `.joblib` y **verifica** que las métricas coincidan con la ficha técnica.
- **Modelo actual (v2.0.0):** XGBoost · ROC AUC 0.840 · PR AUC 0.354 · Recall 0.82 · F1 0.36 · PPV banda `alto` 27.2% (detalle completo en [`docs/MODELO_ML.md`](docs/MODELO_ML.md))
- **Postman:** `postman/HealthCure_API.postman_collection.json` con todos los endpoints
- **Catálogo CIE-10:** `GET /api/v1/catalogos/cie10` consulta el catálogo público de la NLM y traduce el término con `SINONIMOS` en `app/services/cie10_service.py` (español → inglés). Solo se traduce la **búsqueda**; el código elegido siempre es CIE-10 real y el médico lo confirma. No se usa la ICD-API de la OMS porque su ICD-10 solo está en inglés y no ofrece búsqueda por texto (el español existe únicamente en ICD-11, cuyos códigos no sirven para el FUA). Para ampliar vocabulario, añade entradas a ese diccionario.
- **PDF del FUA:** una sola página por defecto, con los datos en las casillas del formulario oficial y el CIE-10 impreso cuando corresponde. Esto aplica a evaluaciones y atenciones. Solo con `?incluir_anexo=true` se añade la hoja clínica con el resultado del modelo, alertas, signos, tratamiento, indicaciones y recomendaciones.
- **Descripción del FUA de evaluación:** resume el tamizaje con banda, índice de 0 a 100, factores registrados, protectores y orientación. Se identifica como orientativo y no asigna un diagnóstico médico ni CIE-10. El FUA de la atención conserva el diagnóstico y el CIE-10 que registra el profesional en Consultorio.
- **Frontend:** vive en `frontend/`. El backend sirve su build (`frontend/dist`) en el mismo
  puerto 8000, así que para el uso normal solo hay que compilar: `cd frontend && npm run build`.
  Con `npm run dev` (puerto 5173) queda el modo desarrollo con recarga instantánea y las
  peticiones `/api/*` se redirigen al 8000. La URL del backend se puede forzar con
  `VITE_API_URL` (ver `frontend/.env.example`); por defecto es relativa (`/api/v1`).
- **BD nueva:** `schema.sql` ya incluye todo (triaje, atenciones con `cie10`, controles, auditoría y el contexto de atención)
- **BD existente:** aplicar las migraciones `001` a `009` en orden (`app/resources/migrations/`); las de columnas nuevas también están como script idempotente: `python -m scripts.migrar_cie10_atencion`, `migrar_contexto_atencion`, `migrar_categoria_paciente` y `migrar_alertas_clinicas`

---

## 📚 Documentación Adicional

- **Alertas ante datos críticos y sus límites:** [`docs/ALERTAS_CLINICAS.md`](docs/ALERTAS_CLINICAS.md). Aplicar `python -m scripts.migrar_alertas_clinicas` en bases existentes.

- **Categoría General / Gestante / Puérpera, datos maternos, historial y FUA final:** [`docs/CONTEXTO_ATENCION.md`](docs/CONTEXTO_ATENCION.md). En bases existentes aplicar `python -m scripts.migrar_contexto_atencion` y `python -m scripts.migrar_categoria_paciente`, y reiniciar el backend.

- **Modelo ML (entrada, entrenamiento, métricas y entregables):** [`docs/MODELO_ML.md`](docs/MODELO_ML.md) — arquitectura del pipeline, qué datos espera, cómo se entrenó/versiona y qué métricas entrega.
- **Ficha del modelo (Model Card):** [`docs/MODEL_CARD.md`](docs/MODEL_CARD.md) — uso previsto y fuera de alcance, datos de entrenamiento, métricas con su interpretación clínica, calibración, evaluación por subgrupos, consideraciones éticas y limitaciones conocidas.
- **Triaje Clínico detallado:** [`docs/TRIAGE_CLINICO.md`](docs/TRIAGE_CLINICO.md) — Arquitectura, reglas clínicas, flujo completo, compatibilidad con evaluaciones antiguas y guía de extensión.
- **Mapeo rutas Frontend ↔ Backend:** [`docs/MAPEO_RUTAS_FRONT_BACK.md`](docs/MAPEO_RUTAS_FRONT_BACK.md) — Rutas de ambos lados, contraste, desalineaciones y lo que falta para integrar.

---

## 🎯 Proyecto Academico — HealthCure CardioPredict

Licencia: Proyecto académico
