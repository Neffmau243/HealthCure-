# Auditoría y trazabilidad

Registra **quién hizo qué, sobre qué registro y cuándo**: inicios de sesión (y los fallidos), altas, ediciones,
activaciones, consultas de datos clínicos, descargas de FUA y exportaciones. Solo los **administradores** ven la
pantalla *Auditoría* y su API. Es la evidencia que pide la normativa de protección de datos de salud (Ley 29733)
ante la pregunta «¿quién vio el historial de este paciente?».

## 1. Qué se registra

| Acción | Ejemplos |
|---|---|
| `login` / `login_fallido` | Inicio de sesión correcto; intento rechazado o bloqueado por exceso de intentos (se guarda el correo intentado, nunca la clave) |
| `crear` / `editar` | Paciente, evaluación, atención, control, usuario, distrito, localidad |
| `activar` / `desactivar` | Cuentas de usuario y catálogos |
| `consultar` | Ficha de paciente, historial de evaluaciones/atenciones, evolución, listados |
| `descargar` / `exportar` | FUA de evaluación o atención; CSV de reportes y de la propia bitácora |
| `verificar` | Cada vez que un admin verifica la integridad |

También queda registrado lo **rechazado** (401 sin sesión, 403 sin permiso, 4xx): un intento fallido es tan
importante como uno exitoso.

**No se registra** (por privacidad y para evitar ruido): contraseñas, tokens, cuerpos de las peticiones, nombres ni
documentos de pacientes (solo su `id`; en `/pacientes/by-documento/…` el documento se enmascara como `{documento}`),
dashboard, catálogos, `/health`, `/docs` ni archivos estáticos.

## 2. Cómo funciona

```
Petición → AuditoriaMiddleware (ASGI) → router → servicio → BD
                │  (si la ruta está en el catálogo)
                └─ al terminar la respuesta → AuditoriaService.registrar → tabla auditoria
```

* **Middleware** (`app/middleware/auditoria.py`): catálogo de rutas (método + patrón → acción, módulo, entidad).
  No modifica ningún router. Se ejecuta **después** de enviar la respuesta: si falla el registro solo se escribe
  un aviso en el log y la API sigue normal.
* **Usuario**: se obtiene del JWT (`sub`) y se **copia** nombre y rol en el registro (sin clave foránea), así el
  historial se entiende aunque luego se edite o desactive al usuario.
* **Id del registro afectado**: de la URL (`/pacientes/12`) o de la respuesta en las altas (`POST` → `id`).

## 3. Cadena de hashes (detección de manipulación)

Cada fila guarda `hash = SHA-256(hash_previo + datos de la fila)`. Si alguien edita o borra una fila directamente
en MySQL, el hash deja de coincidir. `GET /api/v1/auditoria/verificar` recorre toda la cadena e informa el primer
registro afectado (modificado, o hueco por borrado).

Límites honestos:
* Detecta alteraciones, **no las impide**. Quien tenga acceso total a MySQL podría recalcular toda la cadena.
  Para endurecerlo: usuario de BD de la app solo con `INSERT`/`SELECT` sobre `auditoria` y, opcionalmente,
  triggers `BEFORE UPDATE/DELETE` que lancen error.
* La serialización de la cadena usa un candado en memoria y `SELECT … FOR UPDATE`; está pensada para un
  despliegue de un proceso (uvicorn sin varios workers).

## 4. API (solo admin)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v1/auditoria/eventos` | Bitácora paginada. Filtros: `desde`, `hasta`, `usuario_id`, `modulo`, `accion`, `exito`, `entidad`, `entidad_id`, `q`, `limit` (≤100), `offset` |
| GET | `/api/v1/auditoria/resumen?dias=7\|30\|90` | KPIs, serie diaria y conteos por módulo, acción y usuario |
| GET | `/api/v1/auditoria/verificar` | Verifica la cadena de hashes |
| GET | `/api/v1/auditoria/export` | CSV con los mismos filtros (máx. 5000 filas; neutraliza fórmulas de Excel) |

No existen rutas para crear, editar ni borrar registros.

## 5. Archivos

| Capa | Archivo |
|---|---|
| Modelo | `app/models/auditoria.py` |
| Migración | `app/resources/migrations/006_auditoria.sql` (y sección 8 de `schema.sql`) |
| Middleware | `app/middleware/auditoria.py` |
| Repository | `app/repositories/auditoria_repository.py` |
| Service | `app/services/auditoria_service.py` |
| Schemas / API | `app/schemas/auditoria.py`, `app/api/v1/auditoria.py` |
| Tests | `app/tests/test_auditoria.py` (32), `frontend/tests/auditoria.test.mjs` |
| Frontend | `pages/AuditoriaPage.jsx`, `components/auditoria/*`, `services/auditoria.js`, `utils/auditoria.js` |

## 6. Puesta en marcha

1. Ejecutar la migración `006_auditoria.sql` en la base (una vez por base de datos).
2. `cd frontend && npm run build` y reiniciar uvicorn.
3. Entrar como administrador → menú **Administración → Auditoría**.
