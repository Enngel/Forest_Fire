"""
serializers.py — Serializadores DRF para la API de simulación.

Los serializadores (serializers) de Django REST Framework cumplen dos funciones:
    1. VALIDACIÓN: comprueban que los datos de entrada del cliente sean correctos
       antes de procesarlos. Si hay errores, devuelven un 400 Bad Request con
       mensajes descriptivos.
    2. SERIALIZACIÓN: convierten objetos Python (modelos Django) a formato JSON
       para las respuestas de la API.

¿Por qué la validación se centraliza aquí y no en el modelo o en las vistas?
    - El serializer es la FRONTERA del sistema: todo dato externo pasa por él.
    - Es REUTILIZABLE: si añadimos otra vista, usa la misma validación.
    - Genera mensajes de error estandarizados en JSON.
    - Ver PREGUNTAS.md, pregunta 4 para más detalles.
"""

from rest_framework import serializers
from .models import Simulacion


class SimulationCreateSerializer(serializers.Serializer):
    """
    Valida los parámetros de creación de una simulación nueva.

    Se usa en el endpoint POST /api/simulations/ para asegurar que
    el cliente envía valores correctos antes de crear la simulación.

    Campos de entrada:
        size (int):  Lado de la cuadrícula. Debe estar entre 20 y 200.
                     Valores menores pierden interés estadístico.
                     Valores mayores hacen la API muy lenta.

        p (float):   Probabilidad de crecimiento. Rango: (0, 1].
                     Controla qué tan rápido se regeneran los árboles.

        f (float):   Probabilidad de ignición por rayo. Rango: (0, 1].
                     Controla la frecuencia de incendios espontáneos.

    ¿Por qué los nombres son "size", "p" y "f" en la API?
    Porque el frontend JavaScript envía estos nombres y son los estándar
    del modelo Drossel-Schwabl. Internamente en el modelo Django se
    almacenan como tamaño, probabilidad_crecimiento y probabilidad_ignicion.
    """

    size = serializers.IntegerField(
        min_value=20,
        max_value=200,
        help_text="Lado de la cuadrícula cuadrada. Rango válido: [20, 200].",
    )
    p = serializers.FloatField(
        min_value=0.0001,
        max_value=1.0,
        help_text="Probabilidad de crecimiento de árbol por paso (notación: p).",
    )
    f = serializers.FloatField(
        min_value=0.0001,
        max_value=1.0,
        help_text="Probabilidad de ignición espontánea por rayo (notación: f).",
    )

    def validate(self, atributos):
        """
        Validación cruzada: p debe ser mayor que f para un comportamiento realista.

        ¿Por qué esta restricción?
        En el modelo Drossel-Schwabl, si f >= p, los rayos serían más frecuentes
        que el crecimiento de árboles. El bosque nunca se recuperaría y la
        simulación sería una cuadrícula casi vacía sin interés.

        Parámetros:
            atributos (dict): Diccionario con los campos validados individualmente.

        Retorna:
            dict: Los mismos atributos si pasan la validación cruzada.

        Lanza:
            ValidationError: Si f >= p.
        """
        probabilidad_crecimiento = atributos.get("p")
        probabilidad_ignicion = atributos.get("f")

        if (
            probabilidad_crecimiento is not None
            and probabilidad_ignicion is not None
            and probabilidad_ignicion >= probabilidad_crecimiento
        ):
            raise serializers.ValidationError(
                "Para un comportamiento realista del modelo, p debe ser mayor que f "
                "(los árboles crecen más rápido de lo que fulminan los rayos)."
            )
        return atributos


class SimulationStepSerializer(serializers.Serializer):
    """
    Valida los parámetros del endpoint de avance de pasos.

    Se usa en POST /api/simulations/{id}/step/ para validar cuántos
    pasos se quieren avanzar.

    Campos de entrada:
        steps (int): Número de pasos a avanzar. Por defecto 1.
                     Mínimo 1 (al menos un paso).
                     Máximo 1000 (evita bloquear el servidor con cálculos
                     demasiado largos).
    """

    steps = serializers.IntegerField(
        default=1,
        min_value=1,
        max_value=1000,
        help_text="Número de pasos a avanzar. Por defecto 1, máximo 1000.",
    )


class SimulationPatchSerializer(serializers.Serializer):
    """
    Valida los parámetros de modificación en caliente de p y/o f.

    Se usa en PATCH /api/simulations/{id}/ para permitir cambiar los
    parámetros de la simulación sin reiniciarla. Esto es útil para
    experimentar con diferentes valores durante la ejecución.

    Campos de entrada (ambos opcionales, pero al menos uno requerido):
        p (float, opcional): Nueva probabilidad de crecimiento.
        f (float, opcional): Nueva probabilidad de ignición.
    """

    p = serializers.FloatField(
        required=False,
        min_value=0.0001,
        max_value=1.0,
        help_text="Nueva probabilidad de crecimiento de árbol.",
    )
    f = serializers.FloatField(
        required=False,
        min_value=0.0001,
        max_value=1.0,
        help_text="Nueva probabilidad de ignición espontánea.",
    )

    def validate(self, atributos):
        """
        Comprueba que al menos uno de los campos fue proporcionado.

        No tiene sentido hacer un PATCH sin cambiar nada.

        Parámetros:
            atributos (dict): Campos validados.

        Retorna:
            dict: Los atributos si al menos uno está presente.

        Lanza:
            ValidationError: Si no se proporcionó ni p ni f.
        """
        if not atributos:
            raise serializers.ValidationError(
                "Debes proporcionar al menos uno de los campos: p, f."
            )
        return atributos


class SimulationResponseSerializer(serializers.ModelSerializer):
    """
    Serializa el estado completo de una simulación para las respuestas de la API.

    Convierte un objeto Simulacion (modelo Django) a un diccionario JSON
    que se envía como respuesta al cliente. Incluye todos los campos del
    modelo más la densidad de árboles calculada.

    ¿Por qué ModelSerializer y no Serializer?
    Porque está directamente ligado al modelo Simulacion. ModelSerializer
    genera automáticamente los campos a partir de los campos del modelo,
    evitando duplicar definiciones.

    Campos de salida (los nombres que recibe el frontend JavaScript):
        id:             UUID de la simulación (mapeado desde 'identificador').
        size:           Lado de la cuadrícula (mapeado desde 'tamaño').
        p:              Probabilidad de crecimiento (mapeado desde 'probabilidad_crecimiento').
        f:              Probabilidad de ignición (mapeado desde 'probabilidad_ignicion').
        grid:           Estado actual de la cuadrícula (mapeado desde 'cuadricula').
        steps:          Número de pasos ejecutados (mapeado desde 'pasos_ejecutados').
        tree_density:   Fracción de celdas con árbol [0.0, 1.0] (propiedad calculada).
        fire_histogram: Histograma acumulado (mapeado desde 'histograma_incendios').
        created_at:     Fecha/hora de creación ISO 8601 (mapeado desde 'fecha_creacion').
        updated_at:     Fecha/hora de última modificación (mapeado desde 'fecha_actualizacion').
    """

    # ─── Campos mapeados: nombre de la API → campo del modelo ────────
    # Usamos 'source' para que la API devuelva nombres en inglés (que es lo
    # que el frontend JavaScript espera) pero internamente use los campos
    # en español del modelo.

    id = serializers.UUIDField(source="identificador", read_only=True)
    size = serializers.IntegerField(source="tamaño", read_only=True)
    p = serializers.FloatField(source="probabilidad_crecimiento", read_only=True)
    f = serializers.FloatField(source="probabilidad_ignicion", read_only=True)
    grid = serializers.JSONField(source="cuadricula", read_only=True)
    steps = serializers.IntegerField(source="pasos_ejecutados", read_only=True)
    tree_density = serializers.FloatField(source="densidad_arboles", read_only=True)
    fire_histogram = serializers.JSONField(source="histograma_incendios", read_only=True)
    created_at = serializers.DateTimeField(source="fecha_creacion", read_only=True)
    updated_at = serializers.DateTimeField(source="fecha_actualizacion", read_only=True)

    class Meta:
        model = Simulacion
        fields = [
            "id",
            "size",
            "p",
            "f",
            "grid",
            "steps",
            "tree_density",
            "fire_histogram",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
