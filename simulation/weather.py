"""
weather.py — Integración con la API abierta Open-Meteo.

Este módulo conecta con la API gratuita de Open-Meteo para obtener datos
meteorológicos reales y sugerir valores de probabilidad_crecimiento (p) y
probabilidad_ignicion (f) basados en las condiciones climáticas actuales
de una ciudad.

¿Por qué las llamadas HTTP se hacen desde el servidor Django?
    - El cliente JavaScript NUNCA contacta directamente con Open-Meteo.
    - Esto centraliza la lógica, evita problemas de CORS y permite
      implementar cacheo o rate-limiting en el futuro.

Flujo completo:
    1. Geocodificación: nombre de ciudad → (latitud, longitud)
       Usa la API de geocodificación de Open-Meteo.
    2. Meteorología actual: (latitud, longitud) → variables meteorológicas
       Usa la API de pronóstico de Open-Meteo.
    3. Heurística: variables meteorológicas → p y f sugeridos
       Aplica reglas simples para derivar parámetros realistas.
"""

import requests

# ---------------------------------------------------------------------------
# URLs de las APIs externas de Open-Meteo
# ---------------------------------------------------------------------------
# URL_GEOCODIFICACION: convierte nombres de ciudades en coordenadas geográficas.
URL_GEOCODIFICACION = "https://geocoding-api.open-meteo.com/v1/search"

# URL_METEOROLOGIA: obtiene las condiciones meteorológicas actuales para unas coordenadas.
URL_METEOROLOGIA = "https://api.open-meteo.com/v1/forecast"

# ---------------------------------------------------------------------------
# Valores base de probabilidad de crecimiento y probabilidad de ignición
# ---------------------------------------------------------------------------
# Estos son los valores "neutros" sobre los que la heurística aplica modificadores.
# Se eligieron porque producen un comportamiento realista del autómata:
#   - PROBABILIDAD_CRECIMIENTO_BASE = 0.05 → los árboles tardan ~20 pasos en regenerarse.
#   - PROBABILIDAD_IGNICION_BASE = 0.001 → un rayo cae en promedio cada ~1000 pasos por celda.
PROBABILIDAD_CRECIMIENTO_BASE = 0.05
PROBABILIDAD_IGNICION_BASE = 0.001

# Tiempo máximo de espera para las peticiones HTTP a Open-Meteo (en segundos).
# Si el servidor externo no responde en este tiempo, se lanza una excepción.
TIEMPO_ESPERA_MAXIMO = 8


class ErrorServicioMeteorologico(Exception):
    """
    Excepción personalizada lanzada cuando no se puede obtener el tiempo meteorológico.

    Se usa para diferenciar los errores del servicio meteorológico de otros errores
    genéricos de Python. La vista (WeatherView) captura esta excepción específica
    y devuelve un error 502 Bad Gateway al cliente.
    """


def _geocodificar_ciudad(nombre_ciudad: str) -> tuple[float, float]:
    """
    Convierte el nombre de una ciudad en coordenadas geográficas (latitud, longitud).

    Usa la API de geocodificación de Open-Meteo, que es gratuita y no requiere
    clave de API. Devuelve el primer resultado encontrado.

    Parámetros:
        nombre_ciudad (str): Nombre de la ciudad a geocodificar.
                             Ejemplo: "Madrid", "Barcelona", "Buenos Aires".

    Retorna:
        tuple[float, float]: (latitud, longitud) de la ciudad encontrada.
                             Ejemplo: (40.4168, -3.7038) para Madrid.

    Lanza:
        ErrorServicioMeteorologico: Si la ciudad no se encuentra en la base
                                    de datos de Open-Meteo o si hay un error
                                    de red (timeout, DNS, etc.).
    """
    try:
        respuesta = requests.get(
            URL_GEOCODIFICACION,
            params={
                "name": nombre_ciudad,    # Nombre de la ciudad a buscar
                "count": 1,                # Solo necesitamos el primer resultado
                "language": "es",          # Nombres en español
                "format": "json",          # Formato de respuesta
            },
            timeout=TIEMPO_ESPERA_MAXIMO,
        )
        respuesta.raise_for_status()  # Lanza excepción si el código HTTP es >= 400
    except requests.RequestException as error_red:
        raise ErrorServicioMeteorologico(
            f"Error de red en geocodificación: {error_red}"
        ) from error_red

    datos_respuesta = respuesta.json()
    resultados = datos_respuesta.get("results")

    if not resultados:
        raise ErrorServicioMeteorologico(
            f"Ciudad no encontrada: '{nombre_ciudad}'"
        )

    ubicacion = resultados[0]
    return ubicacion["latitude"], ubicacion["longitude"]


def _obtener_meteorologia(latitud: float, longitud: float) -> dict:
    """
    Obtiene las variables meteorológicas actuales para unas coordenadas.

    Solicita a Open-Meteo tres variables clave que afectan al riesgo de incendio:
        - Velocidad del viento a 10m de altura (km/h)
        - Humedad relativa a 2m de altura (%)
        - Temperatura a 2m de altura (°C)

    Parámetros:
        latitud (float): Latitud geográfica. Rango: [-90, 90].
        longitud (float): Longitud geográfica. Rango: [-180, 180].

    Retorna:
        dict: Diccionario con tres claves:
            - "velocidad_viento" (float): Velocidad del viento en km/h.
            - "humedad_relativa" (float): Humedad relativa en porcentaje.
            - "temperatura" (float): Temperatura del aire en grados Celsius.

    Lanza:
        ErrorServicioMeteorologico: Si la API falla o devuelve datos incompletos.
    """
    try:
        respuesta = requests.get(
            URL_METEOROLOGIA,
            params={
                "latitude": latitud,
                "longitude": longitud,
                "current": "wind_speed_10m,relative_humidity_2m,temperature_2m",
                "wind_speed_unit": "kmh",     # Unidad de velocidad del viento
                "timezone": "auto",            # Detectar zona horaria automáticamente
            },
            timeout=TIEMPO_ESPERA_MAXIMO,
        )
        respuesta.raise_for_status()
    except requests.RequestException as error_red:
        raise ErrorServicioMeteorologico(
            f"Error de red en Open-Meteo: {error_red}"
        ) from error_red

    datos_respuesta = respuesta.json()

    try:
        datos_actuales = datos_respuesta["current"]
        return {
            "wind_speed": float(datos_actuales["wind_speed_10m"]),
            "relative_humidity": float(datos_actuales["relative_humidity_2m"]),
            "temperature": float(datos_actuales["temperature_2m"]),
        }
    except (KeyError, TypeError) as error_datos:
        raise ErrorServicioMeteorologico(
            f"Respuesta inesperada de Open-Meteo: {error_datos}"
        ) from error_datos


def _calcular_parametros_sugeridos(datos_meteorologicos: dict) -> tuple[float, float]:
    """
    Aplica una heurística orientativa para derivar los parámetros p y f
    a partir de las condiciones meteorológicas reales.

    ¿Por qué es solo una heurística y no un modelo predictivo real?
    Porque el modelo Drossel-Schwabl es una simplificación teórica. No existe
    una correspondencia exacta entre variables meteorológicas reales y los
    parámetros del autómata. Esta heurística ofrece valores "razonables"
    que hacen la simulación más interesante según el clima.

    Lógica de ajuste:
        - Viento fuerte (>30 km/h):    Reduce p × 0.6
          Justificación: el viento fuerte derriba árboles jóvenes,
          dificultando la regeneración del bosque.

        - Humedad alta (>70%):         Aumenta p × 1.4 y f × 1.5
          Justificación: la humedad favorece el crecimiento vegetal (más p)
          pero también genera tormentas eléctricas con más rayos (más f).

        - Temperatura alta (>35°C):    Aumenta f × 2.0
          Justificación: el calor extremo seca la vegetación y aumenta
          la actividad eléctrica, haciendo más probable la ignición.

    Parámetros:
        datos_meteorologicos (dict): Diccionario con claves:
            - "wind_speed" (float): Velocidad del viento en km/h.
            - "relative_humidity" (float): Humedad relativa en %.
            - "temperature" (float): Temperatura en °C.

    Retorna:
        tuple[float, float]: (probabilidad_crecimiento, probabilidad_ignicion)
                             Valores ajustados y limitados a rangos razonables.
    """
    probabilidad_crecimiento = PROBABILIDAD_CRECIMIENTO_BASE
    probabilidad_ignicion = PROBABILIDAD_IGNICION_BASE

    velocidad_viento = datos_meteorologicos["wind_speed"]
    humedad_relativa = datos_meteorologicos["relative_humidity"]
    temperatura = datos_meteorologicos["temperature"]

    # ─── Ajuste por viento ────────────────────────────────────────────
    if velocidad_viento > 30:
        probabilidad_crecimiento *= 0.6  # Viento fuerte reduce la regeneración

    # ─── Ajuste por humedad ───────────────────────────────────────────
    if humedad_relativa > 70:
        probabilidad_crecimiento *= 1.4  # Más humedad → mejor crecimiento
        probabilidad_ignicion *= 1.5     # Más humedad → más tormentas eléctricas

    # ─── Ajuste por temperatura ───────────────────────────────────────
    if temperatura > 35:
        probabilidad_ignicion *= 2.0     # Calor extremo → más igniciones

    # ─── Limitar valores a rangos razonables (clipping) ───────────────
    # Se evita que los parámetros tomen valores extremos que hagan
    # la simulación irrealista o aburrida.
    probabilidad_crecimiento = max(0.0001, min(probabilidad_crecimiento, 0.3))
    probabilidad_ignicion = max(0.0001, min(probabilidad_ignicion, 0.05))

    return round(probabilidad_crecimiento, 6), round(probabilidad_ignicion, 6)


def get_suggested_parameters(nombre_ciudad: str) -> dict:
    """
    Punto de entrada principal del módulo meteorológico.

    Orquesta todo el flujo: geocodificación → datos meteorológicos → heurística.
    Este es el método que llama la vista WeatherView.

    Parámetros:
        nombre_ciudad (str): Nombre de la ciudad para la cual obtener
                             los parámetros sugeridos.

    Retorna:
        dict: Diccionario con toda la información relevante:
            - "city" (str): Nombre de la ciudad consultada.
            - "latitude" (float): Latitud geográfica.
            - "longitude" (float): Longitud geográfica.
            - "weather" (dict): Datos meteorológicos crudos (temperatura,
              humedad, velocidad del viento).
            - "suggested_p" (float): Probabilidad de crecimiento sugerida.
            - "suggested_f" (float): Probabilidad de ignición sugerida.

    Lanza:
        ErrorServicioMeteorologico: Si cualquier paso del flujo falla.
    """
    latitud, longitud = _geocodificar_ciudad(nombre_ciudad)
    datos_meteorologicos = _obtener_meteorologia(latitud, longitud)
    probabilidad_crecimiento, probabilidad_ignicion = _calcular_parametros_sugeridos(
        datos_meteorologicos
    )

    return {
        "city": nombre_ciudad,
        "latitude": latitud,
        "longitude": longitud,
        "weather": datos_meteorologicos,
        "suggested_p": probabilidad_crecimiento,
        "suggested_f": probabilidad_ignicion,
    }


# ═══════════════════════════════════════════════════════════════════════════
# ALIAS DE COMPATIBILIDAD
# ═══════════════════════════════════════════════════════════════════════════
# La vista WeatherView importa WeatherServiceError por su nombre original.
WeatherServiceError = ErrorServicioMeteorologico
