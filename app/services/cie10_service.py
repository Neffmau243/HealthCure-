"""
cie10_service.py — BÚSQUEDA DE CÓDIGOS CIE-10 EN UN CATÁLOGO PÚBLICO

Usa el Clinical Table Search Service de la NLM (National Library of Medicine),
que es gratuito y NO pide API key:

    GET https://clinicaltables.nlm.nih.gov/api/icd10cm/v3/search
        ?sf=code,name&terms=hypertension&maxList=10

La respuesta tiene la forma [total, [códigos], null, [[código, descripción], ...]].
Aquí solo se traduce a una lista de CodigoCie10 para el frontend.

────────────────────────────────────────────────────────────────────────
BÚSQUEDA EN ESPAÑOL (SINONIMOS)
────────────────────────────────────────────────────────────────────────
El catálogo está en inglés, así que "hipertensión" no encontraría nada.
Antes de consultar, el término pasa por un diccionario clínico español→inglés
(SINONIMOS): "hipertensión" se busca como "hypertension".

Esto SOLO cambia la palabra con la que se consulta, nunca elige un código:
el profesional sigue viendo los códigos reales del catálogo y decide.

Si la traducción no devuelve nada, se reintenta con el término original tal
como lo escribió el médico. Y si tampoco hay resultados, el formulario sigue
funcionando a mano.

────────────────────────────────────────────────────────────────────────
POR QUÉ NO SE USA LA API DE LA OMS
────────────────────────────────────────────────────────────────────────
Se evaluó la ICD-API de la OMS (https://icd.who.int/icdapi):

  1. Su lista oficial de versiones soportadas da ICD-10 2019/2016/2010
     únicamente en inglés ("en"); el español solo existe para ICD-11.
  2. Su propio Swagger advierte que en los endpoints de ICD-10
     "the search is not provided": no hay búsqueda por texto.
  3. ICD-11 usa OTROS códigos (5A11 = diabetes tipo 2, frente a E11 en
     CIE-10), así que no sirven para la casilla CIE-10 del FUA peruano.

Por eso: códigos CIE-10 reales + traducción del término en el cliente.

⚠️ PRIVACIDAD: el proveedor registra la URL completa de cada consulta.
   NUNCA le envíes nombre, DNI, historia clínica ni texto de una consulta:
   solo el término diagnóstico (vocabulario médico público).

⚠️ ALCANCE: la tabla es ICD-10-CM (modificación clínica de EE.UU.), no la
   CIE-10 de la OMS que usa el SIS peruano. Para diagnósticos comunes los
   códigos coinciden; el profesional siempre puede corregir a mano.

La búsqueda se cachea en memoria: escribir "diabetes" letra por letra no
genera una petición por pulsación ni martillea el servicio público.
"""
from __future__ import annotations

import json
import unicodedata
from functools import lru_cache
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from app.schemas.cie10 import CodigoCie10

URL_BASE = "https://clinicaltables.nlm.nih.gov/api/icd10cm/v3/search"
TIEMPO_ESPERA_SEGUNDOS = 6
MINIMO_CARACTERES = 3
LIMITE_MAXIMO = 20

# ────────────────────────────────────────────────────────────────────────
# DICCIONARIO DE TÉRMINOS CLÍNICOS ESPAÑOL → INGLÉS
# ────────────────────────────────────────────────────────────────────────
# Claves: sin tildes y en minúsculas (la normalización las quita antes).
# Valores: el término en inglés que entiende el catálogo.
# Se prioriza el vocabulario de este consultorio: cardiovascular, metabólico,
# respiratorio, materno y las consultas más frecuentes en atención primaria.
SINONIMOS: dict[str, str] = {
    # Cardiovascular
    "hipertension": "hypertension",
    "hipertension arterial": "essential hypertension",
    "presion alta": "hypertension",
    "hipotension": "hypotension",
    "infarto": "myocardial infarction",
    "infarto de miocardio": "acute myocardial infarction",
    "infarto agudo de miocardio": "acute myocardial infarction",
    "angina": "angina pectoris",
    "insuficiencia cardiaca": "heart failure",
    "insuficiencia cardiaca congestiva": "congestive heart failure",
    "arritmia": "arrhythmia",
    "fibrilacion auricular": "atrial fibrillation",
    "taquicardia": "tachycardia",
    "bradicardia": "bradycardia",
    "palpitaciones": "palpitations",
    "soplo cardiaco": "heart murmur",
    "accidente cerebrovascular": "cerebrovascular disease",
    "acv": "cerebrovascular disease",
    "derrame cerebral": "cerebral infarction",
    "trombosis": "thrombosis",
    "embolia": "embolism",
    "varices": "varicose veins",
    "hemorroides": "hemorrhoids",
    "dolor toracico": "chest pain",
    "dolor de pecho": "chest pain",
    # Metabólico
    "diabetes": "diabetes",
    "diabetes mellitus": "diabetes mellitus",
    "diabetes tipo 2": "type 2 diabetes mellitus",
    "diabetes tipo 1": "type 1 diabetes mellitus",
    "colesterol alto": "hypercholesterolemia",
    "hipercolesterolemia": "hypercholesterolemia",
    "dislipidemia": "dyslipidemia",
    "trigliceridos altos": "hypertriglyceridemia",
    "obesidad": "obesity",
    "sobrepeso": "overweight",
    "desnutricion": "malnutrition",
    "hipotiroidismo": "hypothyroidism",
    "hipertiroidismo": "hyperthyroidism",
    # Hábitos
    "tabaquismo": "tobacco use",
    "fumador": "tobacco use",
    "alcoholismo": "alcohol dependence",
    # Renal
    "enfermedad renal cronica": "chronic kidney disease",
    "insuficiencia renal": "renal failure",
    "infeccion urinaria": "urinary tract infection",
    "litiasis renal": "kidney stone",
    # Respiratorio
    "asma": "asthma",
    "epoc": "chronic obstructive pulmonary disease",
    "neumonia": "pneumonia",
    "bronquitis": "bronchitis",
    "tuberculosis": "tuberculosis",
    "infeccion respiratoria": "respiratory infection",
    "faringitis": "pharyngitis",
    "amigdalitis": "tonsillitis",
    "rinitis": "rhinitis",
    "disnea": "dyspnea",
    "tos": "cough",
    # Digestivo
    "gastritis": "gastritis",
    "ulcera gastrica": "gastric ulcer",
    "reflujo": "gastroesophageal reflux",
    "cirrosis": "cirrhosis",
    "hepatitis": "hepatitis",
    "dolor abdominal": "abdominal pain",
    "nauseas": "nausea",
    "vomito": "vomiting",
    "diarrea": "diarrhea",
    "estrenimiento": "constipation",
    # Hematológico
    "anemia": "anemia",
    "anemia ferropenica": "iron deficiency anemia",
    "hemorragia": "hemorrhage",
    # Neuro / salud mental
    "cefalea": "headache",
    "migrana": "migraine",
    "mareo": "dizziness",
    "epilepsia": "epilepsy",
    "depresion": "depression",
    "ansiedad": "anxiety",
    "insomnio": "insomnia",
    # Osteomuscular
    "artrosis": "osteoarthritis",
    "artritis": "arthritis",
    "lumbalgia": "low back pain",
    "dolor lumbar": "low back pain",
    "fractura": "fracture",
    "osteoporosis": "osteoporosis",
    # Piel / ojos / infecciones
    "dermatitis": "dermatitis",
    "psoriasis": "psoriasis",
    "conjuntivitis": "conjunctivitis",
    "herida": "wound",
    "fiebre": "fever",
    # Materno
    "embarazo": "pregnancy",
    "gestante": "pregnancy",
    "puerpera": "puerperium",
    "control prenatal": "prenatal care",
    "amenaza de aborto": "threatened abortion",
    # Otros
    "cancer": "neoplasm",
    "tumor": "neoplasm",
}

# Palabras que no aportan a la búsqueda y rompen el AND del catálogo.
SIN_APORTE = {
    "de", "del", "la", "el", "los", "las", "y", "o", "u", "con", "por",
    "para", "en", "un", "una", "al", "su", "sus", "que",
}


class Cie10NoDisponible(RuntimeError):
    """El catálogo externo no respondió. No es un error de los datos del médico."""


# ────────────────────────────────────────────────────────────────────────
# TRADUCCIÓN DEL TÉRMINO
# ────────────────────────────────────────────────────────────────────────

def _normalizar(texto: str) -> str:
    """Minúsculas y sin tildes: 'Hipertensión' → 'hipertension'."""
    descompuesto = unicodedata.normalize("NFD", (texto or "").strip().lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _traducir(termino: str) -> str:
    """
    Convierte el término del médico al que entiende el catálogo.

    Prueba primero la frase completa ('dolor de pecho'), y si no está en el
    diccionario traduce palabra por palabra descartando las que no aportan.
    Un término desconocido se devuelve tal cual.
    """
    normalizado = _normalizar(termino)
    if not normalizado:
        return ""
    if normalizado in SINONIMOS:
        return SINONIMOS[normalizado]

    palabras = []
    for palabra in normalizado.split():
        if palabra in SIN_APORTE:
            continue
        palabras.append(SINONIMOS.get(palabra, palabra))
    return " ".join(palabras)


# ────────────────────────────────────────────────────────────────────────
# CONSULTA AL CATÁLOGO
# ────────────────────────────────────────────────────────────────────────

def _parsear(crudo, limite: int) -> list[CodigoCie10]:
    """
    Traduce la respuesta cruda de la NLM a la lista de códigos.

    Es tolerante a propósito: si el proveedor cambia el formato o responde
    algo inesperado, devuelve una lista vacía en vez de reventar la pantalla.
    """
    if not isinstance(crudo, list) or len(crudo) < 4:
        return []
    filas = crudo[3] or []
    if not isinstance(filas, list):
        return []
    codigos: list[CodigoCie10] = []
    for fila in filas[:limite]:
        if not isinstance(fila, list) or len(fila) < 2:
            continue
        codigo = str(fila[0] or "").strip()
        descripcion = " ".join(str(fila[1] or "").split())
        if codigo and descripcion:
            codigos.append(CodigoCie10(codigo=codigo, descripcion=descripcion))
    return codigos


def _consultar(termino: str, limite: int) -> list[CodigoCie10]:
    """Hace la única petición HTTP del módulo. Lanza Cie10NoDisponible si falla."""
    consulta = urlencode({"sf": "code,name", "terms": termino, "maxList": limite})
    try:
        with urlopen(f"{URL_BASE}?{consulta}", timeout=TIEMPO_ESPERA_SEGUNDOS) as respuesta:
            crudo = json.loads(respuesta.read().decode("utf-8"))
    except (URLError, TimeoutError, OSError, ValueError) as error:
        raise Cie10NoDisponible(
            "El catálogo CIE-10 no está disponible en este momento. "
            "Escribe el diagnóstico a mano y vuelve a intentarlo luego."
        ) from error
    return _parsear(crudo, limite)


@lru_cache(maxsize=256)
def _buscar_cacheado(termino: str, limite: int) -> tuple[CodigoCie10, ...]:
    """Envuelve la consulta con caché (los errores NO se cachean)."""
    return tuple(_consultar(termino, limite))


def buscar_cie10(termino: str, limite: int = 10) -> list[CodigoCie10]:
    """
    Busca códigos CIE-10 que coincidan con el término, en español o en inglés.

    Parámetros:
        termino: parte del diagnóstico (mínimo 3 caracteres, sin datos del paciente)
        limite:  cuántos códigos devolver (1 a 20)

    Retorna una lista de CodigoCie10 (vacía si no hay coincidencias).
    Lanza ValueError si el término es demasiado corto.
    Lanza Cie10NoDisponible si el catálogo externo no responde.
    """
    limpio = " ".join((termino or "").split())
    if len(limpio) < MINIMO_CARACTERES:
        raise ValueError(f"Escribe al menos {MINIMO_CARACTERES} caracteres del diagnóstico.")
    limite = max(1, min(int(limite), LIMITE_MAXIMO))

    traduccion = _traducir(limpio)
    resultados = list(_buscar_cacheado(traduccion.casefold(), limite))

    # Si la traducción no encontró nada, se respeta lo que escribió el médico
    # (puede haber usado el nombre en inglés o una sigla que no está en el diccionario).
    if not resultados and traduccion.casefold() != limpio.casefold():
        resultados = list(_buscar_cacheado(limpio.casefold(), limite))

    return resultados
