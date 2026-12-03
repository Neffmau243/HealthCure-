"""
rate_limit.py — LÍMITE DE INTENTOS FALLIDOS DE LOGIN (anti fuerza bruta)

Cuenta los intentos fallidos por (IP + correo) en una ventana de tiempo. Al llegar
al máximo, el login responde 429 hasta que la ventana expire. Un login correcto
borra el contador. Se guarda en memoria (un proceso), suficiente para este despliegue;
al reiniciar el servidor se reinicia el conteo.

Se limita por IP + correo (no solo por correo) para que un atacante no pueda bloquear
a un usuario legítimo desde otra IP.
"""
import threading
import time
from typing import Dict, List

MAX_CLAVES = 10_000  # tope de memoria: ante un ataque masivo se descartan las más viejas


class LimiteIntentos:
    def __init__(self, max_intentos: int = 5, ventana_segundos: int = 900):
        self.max_intentos = max_intentos
        self.ventana = ventana_segundos
        self._fallos: Dict[str, List[float]] = {}
        self._candado = threading.Lock()

    def _vigentes(self, clave: str, ahora: float) -> List[float]:
        marcas = [t for t in self._fallos.get(clave, []) if ahora - t < self.ventana]
        if marcas:
            self._fallos[clave] = marcas
        else:
            self._fallos.pop(clave, None)
        return marcas

    def segundos_de_espera(self, clave: str) -> int:
        """0 si puede intentar; si no, segundos que faltan para que se libere."""
        with self._candado:
            ahora = time.monotonic()
            marcas = self._vigentes(clave, ahora)
            if len(marcas) < self.max_intentos:
                return 0
            return max(1, int(self.ventana - (ahora - marcas[0])) + 1)

    def registrar_fallo(self, clave: str) -> None:
        with self._candado:
            ahora = time.monotonic()
            if len(self._fallos) >= MAX_CLAVES and clave not in self._fallos:
                mas_vieja = min(self._fallos, key=lambda k: self._fallos[k][-1])
                self._fallos.pop(mas_vieja, None)
            self._vigentes(clave, ahora)
            self._fallos.setdefault(clave, []).append(ahora)

    def limpiar(self, clave: str) -> None:
        with self._candado:
            self._fallos.pop(clave, None)

    def reiniciar(self) -> None:
        with self._candado:
            self._fallos.clear()
