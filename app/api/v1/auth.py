"""
auth.py — ENDPOINTS DE AUTENTICACIÓN

Rutas:
  POST /api/v1/auth/register  → Registrar un usuario nuevo
  POST /api/v1/auth/login     → Iniciar sesión (retorna JWT)
  GET  /api/v1/auth/me        → Datos del usuario autenticado

Autenticación: NO requiere token (son públicas, excepto /me).
"""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.auth_service import AuthService
from app.schemas.usuario import UsuarioCreate, UsuarioLogin, UsuarioResponse, TokenResponse
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.rate_limit import LimiteIntentos

_settings = get_settings()
# Anti fuerza bruta (ver app/core/rate_limit.py). Los tests lo reinician con limite_login.reiniciar().
limite_login = LimiteIntentos(_settings.LOGIN_MAX_INTENTOS, _settings.LOGIN_VENTANA_SEGUNDOS)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UsuarioResponse, status_code=status.HTTP_201_CREATED)
def register(data: UsuarioCreate, db: Session = Depends(get_db)):
    """
    Registrar un nuevo usuario en el sistema.

    Body JSON:
      {"nombre": "Dr. García", "email": "garcia@h.com", "password": "123456"}

    SEGURIDAD:
      - Está APAGADO por defecto (REGISTRO_PUBLICO=false): el personal de salud lo
        crea un administrador desde Gestión de Usuarios (POST /api/v1/admin/usuarios).
      - Si se enciende, SIEMPRE crea usuarios con rol "usuario" (no existe campo rol).

    Retorna 201 con los datos del usuario creado (sin password).
    Retorna 403 si el registro público está deshabilitado.
    Retorna 409 si el email ya está registrado.
    """
    if not _settings.REGISTRO_PUBLICO:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El registro público está deshabilitado. Solicita tu cuenta a un administrador.",
        )
    service = AuthService(db)
    try:
        return service.register(data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.post("/login", response_model=TokenResponse)
def login(data: UsuarioLogin, request: Request, db: Session = Depends(get_db)):
    """
    Iniciar sesión y obtener token JWT.

    Body JSON:
      {"email": "garcia@h.com", "password": "123456"}

    Retorna 200 con el token JWT + datos del usuario.
    Retorna 401 si las credenciales son incorrectas.
    Retorna 429 tras demasiados intentos fallidos seguidos (anti fuerza bruta).

    El frontend guarda el token y lo envía en cada request:
      Header: Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
    """
    clave = f"{request.client.host if request.client else '?'}|{data.email.strip().lower()}"
    espera = limite_login.segundos_de_espera(clave)
    if espera:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Demasiados intentos fallidos. Intenta de nuevo en {max(1, round(espera / 60))} min.",
            headers={"Retry-After": str(espera)},
        )
    service = AuthService(db)
    try:
        respuesta = service.login(data.email, data.password)
    except ValueError as e:
        limite_login.registrar_fallo(clave)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    limite_login.limpiar(clave)
    return respuesta


@router.get("/me", response_model=UsuarioResponse)
def get_me(current_user: dict = Depends(get_current_user)):
    """
    Obtener datos del usuario autenticado.

    Requiere: Header Authorization con token JWT válido.

    Retorna 200 con los datos del usuario.
    Retorna 401 si el token es inválido/expirado.
    """
    return current_user
