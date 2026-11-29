# Permisos y separación de funciones

El sistema tiene dos roles. **Cada uno hace solo lo suyo**; el backend lo impone (no depende de que el frontend
oculte botones) y un test recorre toda la API para comprobarlo.

| | Personal de salud (`usuario`) | Administrador (`admin`) |
|---|---|---|
| Registrar / editar pacientes | ✅ (solo los que registró) | ❌ 403 |
| Triaje (nueva evaluación), revisión clínica | ✅ | ❌ 403 |
| Consultorio (atenciones) | ✅ | ❌ 403 |
| Historias clínicas, FUA, «¿Por qué este resultado?» | ✅ | ❌ 403 |
| Seguimiento (programar y cerrar controles, colas, evolución) | ✅ | ❌ 403 |
| Reportes con detalle por paciente (nombres, documentos) | ✅ | ❌ 403 |
| Reportes agregados (dashboard, tendencias, indicadores) | ✅ | ✅ |
| Exportar CSV anonimizado | ❌ 403 | ✅ |
| Gestión de usuarios (altas, roles, activar/desactivar) | ❌ 403 | ✅ |
| Catálogos: crear / editar distritos y localidades | ❌ 403 | ✅ |
| Catálogos: leer distritos y localidades (para los formularios) | ✅ | ✅ |
| Catálogo CIE-10: buscar diagnósticos en el consultorio | ✅ | ❌ 403 |
| Auditoría y verificación de integridad | ❌ 403 | ✅ |

**Por qué el administrador no ve ni hace actos clínicos:** los datos de salud son datos sensibles (Ley 29733).
Quien administra cuentas y revisa la auditoría no necesita leer historias clínicas, y si un administrador pudiera
registrar o editar pacientes, la bitácora no distinguiría un acto clínico de uno administrativo.

## Cómo se impone

* `app/api/deps.py`: `require_admin` (solo `admin`) y `require_clinico` (solo `usuario`); ambas validan el rol **contra la
  base de datos en cada petición**, no contra lo que dice el token. Si desactivas a alguien o le cambias el rol, el
  efecto es inmediato.
* Los routers usan una de las dos dependencias en cada ruta. Las únicas rutas abiertas a ambos roles son las listadas
  como «compartidas» en `app/tests/test_matriz_permisos.py`.
* `frontend/src/constants/roles.js` replica la matriz solo para el menú y las redirecciones; el backend siempre decide.
* Cada rol tiene su propio **Inicio**: el administrador ve el panel de administración; el personal de salud, su espacio
  clínico. En **Reportes**, el administrador ve los agregados y el exportador; el personal de salud ve además el detalle.

## Pruebas

`app/tests/test_matriz_permisos.py` llama a **todas** las rutas con tres identidades (sin sesión, admin, personal de
salud) y exige: 401 sin sesión, 403 al rol equivocado y acceso al rol correcto. Si agregas una ruta y no la declaras en
la matriz, `test_la_matriz_cubre_toda_la_api` falla: ninguna ruta queda abierta por olvido.

## Reglas de cuentas

* El registro público está **apagado** (`REGISTRO_PUBLICO=false`): el personal de salud lo da de alta un administrador.
* Un administrador no puede desactivarse a sí mismo, quitarse el rol ni desactivar al último administrador activo.
* Anti fuerza bruta: 5 intentos fallidos de login por (IP + correo) en 15 minutos → 429 con `Retry-After`
  (`LOGIN_MAX_INTENTOS`, `LOGIN_VENTANA_SEGUNDOS`). Cada intento queda en la bitácora de auditoría.
* Al arrancar, el servidor avisa en el log si usas la clave JWT de ejemplo, CORS abierto o las cuentas de demostración
  con su contraseña por defecto (`app/core/seguridad.py`).

## Antes de presentar o desplegar

1. Cambia `JWT_SECRET_KEY` en tu `.env` (genera una con `python -c "import secrets; print(secrets.token_urlsafe(48))"`).
2. Cambia las contraseñas de las cuentas de demostración (`admin123`, `doctor123`, `enfermera123`) o desactívalas.
3. Pon en `CORS_ORIGINS` la URL real del frontend en lugar de `*`.
