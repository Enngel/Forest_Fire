"""
models.py — Modelo Django para la simulación de incendios forestales.

Este archivo define la estructura de datos que Django persiste en la base de datos.
Cada instancia de la clase Simulacion representa una sesión de simulación independiente,
identificada por un UUID único.

¿Por qué un solo modelo?
    El proyecto solo necesita persistir UN tipo de entidad: la simulación.
    No hay usuarios, roles ni relaciones complejas. Un solo modelo es suficiente.

¿Por qué UUID y no autoincremento (1, 2, 3...)?
    - Los UUIDs son únicos globalmente, lo que permite combinar datos de diferentes
      servidores sin colisiones.
    - Son difíciles de predecir, lo que evita que un usuario adivine el ID de la
      simulación de otro (seguridad por oscuridad).
    - Son el estándar para APIs REST modernas.

¿Por qué JSONField para la cuadrícula?
    La cuadrícula es una lista de listas de enteros (ej: [[0,1,2],[1,0,1]]).
    JSONField de Django permite almacenar esta estructura directamente sin
    necesitar tablas adicionales ni serialización manual.
"""

import uuid
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class Simulacion(models.Model):
    """
    Representa una sesión activa de simulación Drossel–Schwabl.

    Cada simulación tiene su propia cuadrícula, parámetros y estadísticas.
    Múltiples simulaciones pueden existir simultáneamente en la base de datos.

    Atributos del modelo:
        identificador:              UUID único que identifica la simulación.
        tamaño:                     Lado de la cuadrícula cuadrada (20–200).
        probabilidad_crecimiento:   Probabilidad de que una celda vacía genere un árbol (0 < p ≤ 1).
        probabilidad_ignicion:      Probabilidad de ignición por rayo (0 < f ≤ 1).
        cuadricula:                 Estado actual de la cuadrícula como lista de listas JSON.
        pasos_ejecutados:           Número de pasos ejecutados hasta el momento.
        histograma_incendios:       Histograma acumulado {tamaño_incendio: número_ocurrencias}.
        fecha_creacion:             Marca temporal de creación (se establece automáticamente).
        fecha_actualizacion:        Marca temporal de última modificación (se actualiza automáticamente).
    """

    # ─── Identificador único ──────────────────────────────────────────
    # Campo UUID como clave primaria. Se genera automáticamente al crear
    # una nueva simulación. No se puede editar después de la creación.
    identificador = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="Identificador único",
        help_text="UUID generado automáticamente que identifica esta simulación de forma única.",
    )

    # ─── Tamaño de la cuadrícula ──────────────────────────────────────
    # Define el lado de la cuadrícula cuadrada. Una cuadrícula de tamaño=80
    # tiene 80 filas × 80 columnas = 6400 celdas.
    # Restricciones: mínimo 20 (demasiado pequeño pierde interés estadístico),
    #                máximo 200 (más grande sería muy lento para la API).
    tamaño = models.IntegerField(
        validators=[MinValueValidator(20), MaxValueValidator(200)],
        verbose_name="Tamaño de la cuadrícula",
        help_text="Lado de la cuadrícula cuadrada. Rango válido: 20–200.",
    )

    # ─── Probabilidad de crecimiento (p) ─────────────────────────────
    # En cada paso, una celda VACIA se convierte en ARBOL con esta probabilidad.
    # Valores típicos: 0.01–0.1. Valores más altos → bosque más denso.
    probabilidad_crecimiento = models.FloatField(
        validators=[MinValueValidator(0.0001), MaxValueValidator(1.0)],
        verbose_name="Probabilidad de crecimiento",
        help_text="Probabilidad de que una celda vacía genere un árbol por paso.",
    )

    # ─── Probabilidad de ignición por rayo (f) ───────────────────────
    # En cada paso, un ARBOL sin vecinos en llamas puede incendiarse por
    # rayo con esta probabilidad. Valores típicos: 0.0001–0.01.
    probabilidad_ignicion = models.FloatField(
        validators=[MinValueValidator(0.0001), MaxValueValidator(1.0)],
        verbose_name="Probabilidad de ignición",
        help_text="Probabilidad de ignición espontánea por rayo.",
    )

    # ─── Estado actual de la cuadrícula ───────────────────────────────
    # Se almacena como JSON: una lista de listas con valores 0, 1 o 2.
    # Ejemplo para una cuadrícula 3x3: [[0,1,2],[1,0,1],[2,1,0]]
    cuadricula = models.JSONField(
        verbose_name="Cuadrícula",
        help_text="Estado actual de la cuadrícula: lista de listas con valores 0, 1 o 2.",
    )

    # ─── Contador de pasos ejecutados ─────────────────────────────────
    # Se incrementa cada vez que se llama al endpoint /step/.
    # Permite saber cuántas iteraciones lleva la simulación.
    pasos_ejecutados = models.IntegerField(
        default=0,
        verbose_name="Pasos ejecutados",
        help_text="Número acumulado de pasos de simulación ejecutados.",
    )

    # ─── Histograma acumulado de incendios ────────────────────────────
    # Diccionario {tamaño_incendio: conteo}. Se actualiza en cada paso.
    # Ejemplo: {"1": 42, "3": 15, "12": 2} → hubo 42 incendios de 1 celda,
    #          15 de 3 celdas y 2 de 12 celdas.
    histograma_incendios = models.JSONField(
        default=dict,
        verbose_name="Histograma de incendios",
        help_text="Histograma acumulado de tamaños de incendio: {tamaño: conteo}.",
    )

    # ─── Marcas temporales ────────────────────────────────────────────
    # auto_now_add=True: se establece al crear el registro (no cambia después).
    # auto_now=True: se actualiza automáticamente cada vez que se guarda el registro.
    fecha_creacion = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de creación",
    )
    fecha_actualizacion = models.DateTimeField(
        auto_now=True,
        verbose_name="Fecha de actualización",
    )

    class Meta:
        """
        Metadatos del modelo.

        ordering: Las simulaciones se ordenan por fecha de creación descendente
                  (las más recientes primero). Esto afecta a las consultas con .all().
        verbose_name: Nombre legible en singular para el panel de administración.
        verbose_name_plural: Nombre legible en plural.
        """
        ordering = ["-fecha_creacion"]
        verbose_name = "Simulación"
        verbose_name_plural = "Simulaciones"

    def __str__(self) -> str:
        """
        Representación legible de la simulación para depuración y logs.

        Retorna:
            str: Cadena con el ID abreviado, el tamaño y los pasos ejecutados.
        """
        return (
            f"Simulacion(id={self.identificador}, "
            f"tamaño={self.tamaño}, "
            f"pasos={self.pasos_ejecutados})"
        )

    @property
    def densidad_arboles(self) -> float:
        """
        Calcula la densidad de árboles sobre la cuadrícula actual.

        Es una propiedad calculada (no se almacena en BD). Se recalcula
        cada vez que se accede al campo. Se usa en el serializer para
        incluir esta estadística en las respuestas de la API.

        Retorna:
            float: Fracción de celdas con árbol, entre 0.0 y 1.0.
        """
        from simulation.engine import lista_a_cuadricula, calcular_densidad_arboles
        cuadricula_numpy = lista_a_cuadricula(self.cuadricula)
        return calcular_densidad_arboles(cuadricula_numpy)


# COMPATIBILIDAD
# Las vistas y serializers usan el nombre "Simulation" originalmente.
Simulation = Simulacion
