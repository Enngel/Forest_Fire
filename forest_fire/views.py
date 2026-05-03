"""
views.py — Vistas (endpoints) de la API REST y del cliente web.

Este archivo define TODAS las vistas que maneja el servidor. Cada vista
corresponde a un endpoint de la API documentado en el README.md:

    ┌──────────────────────────────────────────────────────────────────────┐
    │ Método  │ Ruta                              │ Vista                 │
    ├──────────────────────────────────────────────────────────────────────┤
    │ GET     │ /                                 │ IndexView             │
    │ POST    │ /api/simulations/                 │ SimulationListCreate  │
    │ GET     │ /api/simulations/{id}/            │ SimulationDetail      │
    │ PATCH   │ /api/simulations/{id}/            │ SimulationDetail      │
    │ DELETE  │ /api/simulations/{id}/            │ SimulationDetail      │
    │ POST    │ /api/simulations/{id}/step/       │ SimulationStep        │
    │ GET     │ /api/weather/?city={ciudad}       │ WeatherView           │
    └──────────────────────────────────────────────────────────────────────┘

Convenciones de nombres:
    - Todas las variables usan nombres descriptivos en español.
    - Se evitan abreviaturas crípticas (ej. se usa "simulacion" en vez de "s").
    - Los nombres de clase siguen la convención PascalCase de Django.
"""

from django.views import View
from django.http import JsonResponse, HttpResponse
from django.template.loader import render_to_string

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from simulation.models import Simulacion
from simulation.serializers import (
    SimulationCreateSerializer,
    SimulationStepSerializer,
    SimulationPatchSerializer,
    SimulationResponseSerializer,
)
from simulation.engine import (
    crear_cuadricula,
    avanzar_paso,
    cuadricula_a_lista,
    lista_a_cuadricula,
    actualizar_histograma,
)
from simulation.weather import get_suggested_parameters, ErrorServicioMeteorologico


# ═══════════════════════════════════════════════════════════════════════════
# VISTA DEL CLIENTE WEB (HTML)
# ═══════════════════════════════════════════════════════════════════════════

class IndexView(View):
    """
    Sirve la página principal del cliente web (index.html).

    ¿Por qué es una vista de Django y no un archivo estático?
    Porque el HTML se almacena como plantilla de Django dentro de
    simulation/templates/simulation/index.html, lo que permite usar
    el sistema de templates si fuera necesario en el futuro (por ejemplo,
    para inyectar el token CSRF o variables de configuración).

    Método HTTP soportado:
        GET / → Devuelve el HTML completo de la SPA (Single Page Application).
    """

    def get(self, peticion):
        """
        Maneja las peticiones GET a la ruta raíz '/'.

        Parámetros:
            peticion (HttpRequest): Objeto de petición HTTP de Django.
                Contiene metadatos como headers, cookies, etc.

        Retorna:
            HttpResponse: Respuesta HTTP con el contenido HTML de la página
                principal. El content_type se establece como text/html para
                que el navegador lo interprete correctamente.
        """
        contenido_html = render_to_string("simulation/index.html")
        return HttpResponse(contenido_html, content_type="text/html")


# ═══════════════════════════════════════════════════════════════════════════
# LISTAR / CREAR SIMULACIONES
# ═══════════════════════════════════════════════════════════════════════════

class SimulationListCreateView(APIView):
    """
    Endpoint para crear simulaciones nuevas.

    POST /api/simulations/
        Crea una nueva simulación con los parámetros proporcionados.

    ¿Por qué APIView y no ModelViewSet?
    Porque el proyecto solo necesita un subconjunto de operaciones CRUD
    y queremos control explícito sobre cada endpoint. Un ViewSet añadiría
    complejidad innecesaria para este caso de uso.
    """

    def post(self, peticion):
        """
        Crea una nueva simulación de incendio forestal.

        Flujo:
            1. Valida los parámetros de entrada (tamaño, probabilidad_crecimiento,
               probabilidad_ignicion) usando SimulationCreateSerializer.
            2. Genera la cuadrícula inicial con árboles distribuidos aleatoriamente.
            3. Guarda la simulación en base de datos.
            4. Devuelve el estado completo de la simulación recién creada.

        Parámetros de entrada (JSON body):
            size (int):  Lado de la cuadrícula. Rango: [20, 200].
            p (float):   Probabilidad de crecimiento. Rango: (0, 1].
            f (float):   Probabilidad de ignición. Rango: (0, 1].

        Retorna:
            Response: Estado completo de la simulación (201 Created).
            Response: Errores de validación (400 Bad Request).
        """
        # --- Paso 1: Validar los datos de entrada ---
        serializador_entrada = SimulationCreateSerializer(data=peticion.data)
        if not serializador_entrada.is_valid():
            return Response(
                serializador_entrada.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        # --- Paso 2: Extraer los parámetros validados ---
        datos_validados = serializador_entrada.validated_data
        tamaño_cuadricula = datos_validados["size"]
        probabilidad_crecimiento = datos_validados["p"]
        probabilidad_ignicion = datos_validados["f"]

        # --- Paso 3: Generar la cuadrícula inicial ---
        # crear_cuadricula() crea una matriz NxN con árboles distribuidos al azar
        # con una densidad inicial del 50%.
        cuadricula_inicial = crear_cuadricula(tamaño_cuadricula)

        # --- Paso 4: Crear y guardar el objeto en base de datos ---
        # Usamos los nombres de campos en español del modelo Simulacion.
        simulacion_nueva = Simulacion.objects.create(
            tamaño=tamaño_cuadricula,
            probabilidad_crecimiento=probabilidad_crecimiento,
            probabilidad_ignicion=probabilidad_ignicion,
            cuadricula=cuadricula_a_lista(cuadricula_inicial),
        )

        # --- Paso 5: Serializar y devolver la respuesta ---
        serializador_respuesta = SimulationResponseSerializer(simulacion_nueva)
        return Response(
            serializador_respuesta.data,
            status=status.HTTP_201_CREATED,
        )


# ═══════════════════════════════════════════════════════════════════════════
# DETALLE / MODIFICAR / ELIMINAR SIMULACIÓN
# ═══════════════════════════════════════════════════════════════════════════

class SimulationDetailView(APIView):
    """
    Endpoint para consultar, modificar o eliminar una simulación específica.

    GET    /api/simulations/{id}/ → Consultar estado actual.
    PATCH  /api/simulations/{id}/ → Modificar p y/o f en caliente.
    DELETE /api/simulations/{id}/ → Eliminar la simulación.
    """

    def _obtener_simulacion(self, identificador_simulacion):
        """
        Busca una simulación por su UUID en la base de datos.

        Parámetros:
            identificador_simulacion (UUID): El identificador único de la simulación.

        Retorna:
            Simulacion: El objeto de simulación encontrado.
            None: Si la simulación no existe.
        """
        try:
            return Simulacion.objects.get(pk=identificador_simulacion)
        except Simulacion.DoesNotExist:
            return None

    def get(self, peticion, pk):
        """
        Devuelve el estado completo de una simulación.

        Parámetros:
            peticion (HttpRequest): Petición HTTP.
            pk (UUID): Identificador único de la simulación (viene de la URL).

        Retorna:
            Response: Estado completo (200 OK).
            Response: Error 404 si no existe.
        """
        simulacion = self._obtener_simulacion(pk)
        if simulacion is None:
            return Response(
                {"error": "Simulación no encontrada."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializador_respuesta = SimulationResponseSerializer(simulacion)
        return Response(serializador_respuesta.data)

    def patch(self, peticion, pk):
        """
        Modifica los parámetros p y/o f de una simulación en caliente.

        Esto permite ajustar la probabilidad de crecimiento y/o la probabilidad
        de ignición mientras la simulación está en curso, sin reiniciarla.

        Parámetros:
            peticion (HttpRequest): Debe contener al menos uno de: p, f.
            pk (UUID): Identificador de la simulación.

        Retorna:
            Response: Estado actualizado (200 OK).
            Response: Error 404 si no existe.
            Response: Error 400 si los valores son inválidos.
        """
        simulacion = self._obtener_simulacion(pk)
        if simulacion is None:
            return Response(
                {"error": "Simulación no encontrada."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializador_parche = SimulationPatchSerializer(data=peticion.data)
        if not serializador_parche.is_valid():
            return Response(
                serializador_parche.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        datos_actualizados = serializador_parche.validated_data

        # Actualizar solo los campos proporcionados.
        # Usamos los nombres de campos en español del modelo.
        if "p" in datos_actualizados:
            simulacion.probabilidad_crecimiento = datos_actualizados["p"]
        if "f" in datos_actualizados:
            simulacion.probabilidad_ignicion = datos_actualizados["f"]

        simulacion.save()

        serializador_respuesta = SimulationResponseSerializer(simulacion)
        return Response(serializador_respuesta.data)

    def delete(self, peticion, pk):
        """
        Elimina permanentemente una simulación de la base de datos.

        Parámetros:
            peticion (HttpRequest): Petición HTTP.
            pk (UUID): Identificador de la simulación a eliminar.

        Retorna:
            Response: 204 No Content (éxito sin cuerpo de respuesta).
            Response: Error 404 si no existe.
        """
        simulacion = self._obtener_simulacion(pk)
        if simulacion is None:
            return Response(
                {"error": "Simulación no encontrada."},
                status=status.HTTP_404_NOT_FOUND,
            )

        simulacion.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ═══════════════════════════════════════════════════════════════════════════
# AVANZAR PASOS DE LA SIMULACIÓN
# ═══════════════════════════════════════════════════════════════════════════

class SimulationStepView(APIView):
    """
    Endpoint para avanzar la simulación N pasos.

    POST /api/simulations/{id}/step/

    ¿Por qué POST y no GET?
    Porque cada llamada MODIFICA el estado del servidor (avanza la cuadrícula,
    incrementa el contador de pasos, actualiza el histograma). POST es el método
    HTTP correcto para operaciones con efectos secundarios. Si usáramos GET:
        - Se violaría la propiedad de SEGURIDAD (safety): GET no debe tener
          efectos secundarios observables.
        - Se violaría la IDEMPOTENCIA: ejecutar step dos veces produce un estado
          diferente a ejecutarlo una sola vez.
        - Cachés y proxies podrían reutilizar respuestas sin contactar al servidor.
    """

    def post(self, peticion, pk):
        """
        Avanza la simulación el número de pasos indicado.

        Flujo:
            1. Busca la simulación en BD.
            2. Valida el número de pasos solicitado.
            3. Reconstruye la cuadrícula NumPy desde el JSON almacenado.
            4. Ejecuta N pasos del autómata celular Drossel-Schwabl.
            5. Actualiza el histograma de incendios con los nuevos datos.
            6. Guarda el nuevo estado en BD.
            7. Devuelve el estado actualizado.

        Parámetros de entrada (JSON body):
            steps (int, opcional): Número de pasos a avanzar. Por defecto 1.
                                   Rango: [1, 1000].

        Retorna:
            Response: Estado actualizado de la simulación (200 OK).
        """
        # --- Paso 1: Buscar la simulación ---
        try:
            simulacion = Simulacion.objects.get(pk=pk)
        except Simulacion.DoesNotExist:
            return Response(
                {"error": "Simulación no encontrada."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # --- Paso 2: Validar el número de pasos ---
        serializador_pasos = SimulationStepSerializer(data=peticion.data)
        if not serializador_pasos.is_valid():
            return Response(
                serializador_pasos.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )
        numero_de_pasos = serializador_pasos.validated_data["steps"]

        # --- Paso 3: Reconstruir la cuadrícula desde JSON a NumPy ---
        cuadricula_actual = lista_a_cuadricula(simulacion.cuadricula)
        histograma_acumulado = dict(simulacion.histograma_incendios or {})

        # --- Paso 4: Ejecutar N pasos del autómata ---
        for _iteracion in range(numero_de_pasos):
            cuadricula_actual, tamaños_incendios = avanzar_paso(
                cuadricula_actual,
                simulacion.probabilidad_crecimiento,
                simulacion.probabilidad_ignicion,
            )
            # --- Paso 5: Actualizar histograma con los incendios de este paso ---
            histograma_acumulado = actualizar_histograma(
                histograma_acumulado, tamaños_incendios
            )

        # --- Paso 6: Guardar el nuevo estado en base de datos ---
        simulacion.cuadricula = cuadricula_a_lista(cuadricula_actual)
        simulacion.pasos_ejecutados += numero_de_pasos
        simulacion.histograma_incendios = histograma_acumulado
        simulacion.save()

        # --- Paso 7: Devolver la respuesta ---
        serializador_respuesta = SimulationResponseSerializer(simulacion)
        return Response(serializador_respuesta.data)


# ═══════════════════════════════════════════════════════════════════════════
# DATOS METEOROLÓGICOS (OPEN-METEO)
# ═══════════════════════════════════════════════════════════════════════════

class WeatherView(APIView):
    """
    Endpoint para obtener parámetros sugeridos basados en el clima real.

    GET /api/weather/?city={nombre_ciudad}

    Flujo completo:
        1. Recibe el nombre de una ciudad como query parameter.
        2. El servidor contacta con Open-Meteo para geocodificar la ciudad.
        3. Obtiene las variables meteorológicas actuales (temperatura, humedad, viento).
        4. Aplica una heurística para derivar p y f sugeridos.
        5. Devuelve los datos meteorológicos y los parámetros sugeridos.

    ¿Por qué se hace desde el servidor y no desde el cliente JavaScript?
        - Evita problemas de CORS (Open-Meteo podría bloquear peticiones del navegador).
        - Centraliza la lógica de heurística en el backend.
        - El cliente no necesita conocer los detalles de la API externa.
    """

    def get(self, peticion):
        """
        Obtiene datos meteorológicos y parámetros sugeridos para una ciudad.

        Parámetros de entrada (query string):
            city (str): Nombre de la ciudad. Requerido.

        Retorna:
            Response: Datos meteorológicos y p/f sugeridos (200 OK).
            Response: Error si falta el parámetro (400 Bad Request).
            Response: Error si el servicio externo falla (502 Bad Gateway).
        """
        nombre_ciudad = peticion.query_params.get("city", "").strip()

        if not nombre_ciudad:
            return Response(
                {"error": "El parámetro 'city' es obligatorio."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            datos_meteorologicos = get_suggested_parameters(nombre_ciudad)
            return Response(datos_meteorologicos)
        except ErrorServicioMeteorologico as error_servicio:
            return Response(
                {"error": str(error_servicio)},
                status=status.HTTP_502_BAD_GATEWAY,
            )
