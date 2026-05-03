"""
engine.py — Lógica pura de la simulación de incendios forestales (Drossel–Schwabl).

Este módulo implementa el autómata celular de Drossel-Schwabl, que modela
la dinámica de incendios forestales como un sistema autoorganizado críticamente.

¿Por qué este módulo NO importa nada de Django?
    - Para mantener la lógica de simulación completamente independiente del framework web.
    - Esto permite testearlo de forma aislada (sin necesidad de una base de datos).
    - Facilita la reutilización en otros contextos (CLI, notebooks, etc.).

Estados de cada celda:
    0 — VACIA:       La celda no contiene nada (terreno baldío).
    1 — ARBOL:       La celda contiene un árbol vivo.
    2 — EN_LLAMAS:   La celda está ardiendo (se convertirá en VACIA en el siguiente paso).

Reglas del autómata (se aplican SIMULTÁNEAMENTE a todas las celdas):
    1. Celda VACIA → se convierte en ARBOL con probabilidad p (crecimiento).
    2. Celda ARBOL con al menos un vecino EN_LLAMAS → se convierte en EN_LLAMAS (propagación).
    3. Celda ARBOL sin vecinos en llamas → se convierte en EN_LLAMAS con probabilidad f (rayo).
    4. Celda EN_LLAMAS → se convierte en VACIA (el fuego se consume).
"""

import numpy as np
from collections import defaultdict


# ---------------------------------------------------------------------------
# Constantes de estado de cada celda
# ---------------------------------------------------------------------------
# Cada celda de la cuadrícula puede estar en uno de estos tres estados.
# Se usan enteros pequeños para eficiencia en operaciones NumPy.
VACIA = 0         # Terreno baldío sin vegetación
ARBOL = 1         # Celda con un árbol vivo
EN_LLAMAS = 2     # Celda ardiendo (se extinguirá al siguiente paso)


def crear_cuadricula(tamaño: int, densidad_inicial: float = 0.5) -> np.ndarray:
    """
    Crea una cuadrícula inicial con árboles distribuidos aleatoriamente.

    Esta función genera el estado inicial de la simulación: una matriz NxN
    donde cada celda tiene una probabilidad 'densidad_inicial' de contener
    un árbol. Las celdas restantes quedan vacías. No se generan celdas en
    llamas al inicio.

    Parámetros:
        tamaño (int): Lado de la cuadrícula cuadrada (NxN).
                      Define el número de filas y columnas.
                      Ejemplo: tamaño=80 crea una cuadrícula de 80x80 = 6400 celdas.

        densidad_inicial (float): Fracción inicial de celdas que contendrán un árbol.
                                  Valor entre 0.0 (cuadrícula vacía) y 1.0 (llena de árboles).
                                  Por defecto 0.5 (50% de ocupación).

    Retorna:
        np.ndarray: Matriz de shape (tamaño, tamaño) con valores int8.
                    Cada celda contiene 0 (VACIA) o 1 (ARBOL).

    Ejemplo:
        >>> cuadricula = crear_cuadricula(tamaño=80, densidad_inicial=0.5)
        >>> cuadricula.shape
        (80, 80)
    """
    # Creamos una matriz llena de ceros (todas las celdas vacías).
    # Usamos int8 porque solo necesitamos valores 0, 1 y 2.
    cuadricula = np.zeros((tamaño, tamaño), dtype=np.int8)

    # Generamos una matriz de números aleatorios entre 0 y 1.
    # Donde el número aleatorio sea menor que la densidad deseada,
    # colocamos un árbol.
    mascara_arboles = np.random.random((tamaño, tamaño)) < densidad_inicial
    cuadricula[mascara_arboles] = ARBOL

    return cuadricula


def avanzar_paso(
    cuadricula: np.ndarray,
    probabilidad_crecimiento: float,
    probabilidad_ignicion: float,
) -> tuple[np.ndarray, list[int]]:
    """
    Avanza la simulación un único paso aplicando las reglas de Drossel–Schwabl
    de forma simultánea a todas las celdas.

    ¿Por qué se aplican simultáneamente?
    Porque en el modelo de Drossel-Schwabl, todas las celdas se evalúan sobre
    el estado ACTUAL de la cuadrícula. Los cambios se escriben en una COPIA,
    no directamente sobre la cuadrícula original. Esto evita que el orden de
    procesamiento afecte al resultado.

    Reglas (en orden de aplicación):
        Regla 4: EN_LLAMAS → VACIA (el fuego se extingue).
        Regla 2: ARBOL con vecino EN_LLAMAS → EN_LLAMAS (propagación del fuego).
        Regla 3: ARBOL sin vecinos en llamas → EN_LLAMAS con prob. f (rayo).
        Regla 1: VACIA → ARBOL con prob. p (crecimiento de vegetación).

    Parámetros:
        cuadricula (np.ndarray): Estado actual de la cuadrícula. Matriz int8 de shape NxN.
                                 Cada celda contiene 0 (VACIA), 1 (ARBOL) o 2 (EN_LLAMAS).

        probabilidad_crecimiento (float): Probabilidad de que una celda VACIA
                                          genere un nuevo ARBOL en este paso.
                                          Notación matemática del modelo: p.

        probabilidad_ignicion (float): Probabilidad de que un ARBOL sin vecinos
                                       en llamas sea alcanzado por un rayo.
                                       Notación matemática del modelo: f.

    Retorna:
        tuple: (nueva_cuadricula, tamaños_incendios)
            - nueva_cuadricula (np.ndarray): Estado de la cuadrícula tras el paso.
            - tamaños_incendios (list[int]): Lista con el tamaño de cada cluster
              de fuego que se extinguió en este paso (celdas que eran EN_LLAMAS
              y pasan a VACIA). Se usa para el histograma de incendios.
    """
    tamaño = cuadricula.shape[0]
    nueva_cuadricula = cuadricula.copy()

    # Matriz de números aleatorios para decidir crecimiento e ignición.
    # Una sola generación aleatoria para todo el paso (eficiencia).
    numeros_aleatorios = np.random.random((tamaño, tamaño))

    # Máscara booleana: True donde hay celdas actualmente en llamas
    celdas_ardiendo = (cuadricula == EN_LLAMAS)

    # ─── Regla 4: EN_LLAMAS → VACIA ───────────────────────────────────
    # Todo lo que arde se extingue inmediatamente al siguiente paso.
    nueva_cuadricula[celdas_ardiendo] = VACIA

    # ─── Detección de vecinos en llamas (conectividad 4: arriba, abajo, izq, der) ───
    # np.roll desplaza la matriz en una dirección. Al hacer OR de los 4 desplazamientos,
    # obtenemos True en cada celda que tiene AL MENOS un vecino ardiendo.
    # Nota: np.roll es toroidal (conecta bordes), lo que crea un efecto envolvente
    # en los bordes de la cuadrícula.
    tiene_vecino_ardiendo = (
        np.roll(celdas_ardiendo, 1, axis=0)     # Vecino de arriba
        | np.roll(celdas_ardiendo, -1, axis=0)   # Vecino de abajo
        | np.roll(celdas_ardiendo, 1, axis=1)    # Vecino de la izquierda
        | np.roll(celdas_ardiendo, -1, axis=1)   # Vecino de la derecha
    )

    # ─── Regla 2: ARBOL con vecino en llamas → EN_LLAMAS ─────────────
    # El fuego se propaga a árboles adyacentes de forma determinista (100% de probabilidad).
    arboles_que_se_encienden_por_vecino = (cuadricula == ARBOL) & tiene_vecino_ardiendo
    nueva_cuadricula[arboles_que_se_encienden_por_vecino] = EN_LLAMAS

    # ─── Regla 3: ARBOL sin vecinos en llamas → rayo con prob. f ─────
    # Ignición espontánea: simula la caída de un rayo sobre un árbol aislado.
    arboles_que_se_encienden_por_rayo = (
        (cuadricula == ARBOL)
        & ~tiene_vecino_ardiendo
        & (numeros_aleatorios < probabilidad_ignicion)
    )
    nueva_cuadricula[arboles_que_se_encienden_por_rayo] = EN_LLAMAS

    # ─── Regla 1: VACIA → ARBOL con prob. p ──────────────────────────
    # Crecimiento: las celdas vacías pueden regenerar un árbol.
    celdas_donde_crece_arbol = (cuadricula == VACIA) & (numeros_aleatorios < probabilidad_crecimiento)
    nueva_cuadricula[celdas_donde_crece_arbol] = ARBOL

    # ─── Calcular tamaños de los clusters de fuego que mueren ────────
    # Se identifican los grupos conexos de celdas que estaban ardiendo
    # (y que ahora pasan a VACIA) para alimentar el histograma.
    tamaños_incendios = _calcular_tamaños_clusters_fuego(celdas_ardiendo)

    return nueva_cuadricula, tamaños_incendios


def _calcular_tamaños_clusters_fuego(celdas_ardiendo: np.ndarray) -> list[int]:
    """
    Calcula el tamaño de cada cluster (grupo conexo) de celdas en llamas
    usando BFS (Búsqueda en Anchura).

    ¿Por qué BFS y no DFS?
    En cuadrículas grandes con incendios extensos, DFS recursivo podría
    desbordar la pila de Python (RecursionError). BFS iterativo con cola
    evita este problema.

    ¿Para qué sirve?
    El histograma de tamaños de incendio es una de las estadísticas clave
    del modelo Drossel-Schwabl. Muestra una distribución de ley de potencia
    que es evidencia de criticalidad autoorganizada.

    Parámetros:
        celdas_ardiendo (np.ndarray): Máscara booleana de shape NxN.
                                      True en las celdas que están en llamas.

    Retorna:
        list[int]: Lista de enteros donde cada elemento es el número de celdas
                   que forman un cluster de fuego. Ejemplo: [3, 1, 12] significa
                   que hubo 3 incendios: uno de 3 celdas, uno de 1 y uno de 12.
    """
    # Matriz para marcar celdas ya visitadas durante la búsqueda
    celdas_visitadas = np.zeros_like(celdas_ardiendo, dtype=bool)
    lista_tamaños: list[int] = []

    # Obtenemos las coordenadas de todas las celdas que están ardiendo
    filas_ardiendo, columnas_ardiendo = np.where(celdas_ardiendo)

    for fila, columna in zip(filas_ardiendo.tolist(), columnas_ardiendo.tolist()):
        # Si ya visitamos esta celda (pertenece a un cluster ya contado), la saltamos
        if celdas_visitadas[fila, columna]:
            continue

        # ─── BFS: explorar todo el cluster desde esta celda ───
        cola_bfs = [(fila, columna)]
        celdas_visitadas[fila, columna] = True
        tamaño_cluster = 0

        while cola_bfs:
            fila_actual, columna_actual = cola_bfs.pop()
            tamaño_cluster += 1

            # Explorar los 4 vecinos (arriba, abajo, izquierda, derecha)
            for desplazamiento_fila, desplazamiento_columna in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                fila_vecina = fila_actual + desplazamiento_fila
                columna_vecina = columna_actual + desplazamiento_columna

                # Comprobar que el vecino está dentro de los límites de la cuadrícula,
                # que también está ardiendo y que no lo hemos visitado aún
                if (
                    0 <= fila_vecina < celdas_ardiendo.shape[0]
                    and 0 <= columna_vecina < celdas_ardiendo.shape[1]
                    and celdas_ardiendo[fila_vecina, columna_vecina]
                    and not celdas_visitadas[fila_vecina, columna_vecina]
                ):
                    celdas_visitadas[fila_vecina, columna_vecina] = True
                    cola_bfs.append((fila_vecina, columna_vecina))

        lista_tamaños.append(tamaño_cluster)

    return lista_tamaños


def cuadricula_a_lista(cuadricula: np.ndarray) -> list[list[int]]:
    """
    Serializa la cuadrícula NumPy a lista de listas de Python.

    ¿Por qué es necesaria esta conversión?
    Django almacena el estado de la cuadrícula en un campo JSONField de la
    base de datos. JSON no soporta arrays NumPy, así que necesitamos
    convertir la matriz a listas nativas de Python antes de guardar.

    Parámetros:
        cuadricula (np.ndarray): Matriz NumPy de shape NxN con valores int8.

    Retorna:
        list[list[int]]: Representación como lista de listas.
                         Ejemplo: [[0, 1, 2], [1, 0, 1], [2, 1, 0]]
    """
    return cuadricula.tolist()


def lista_a_cuadricula(datos: list[list[int]]) -> np.ndarray:
    """
    Deserializa una lista de listas (desde JSON/BD) a cuadrícula NumPy.

    Es la operación inversa de cuadricula_a_lista(). Se usa al recuperar
    una simulación de la base de datos para continuar los cálculos.

    Parámetros:
        datos (list[list[int]]): Lista de listas leída desde JSONField.

    Retorna:
        np.ndarray: Matriz NumPy de shape NxN con dtype int8.
    """
    return np.array(datos, dtype=np.int8)


def calcular_densidad_arboles(cuadricula: np.ndarray) -> float:
    """
    Calcula la densidad de árboles (fracción de celdas con árbol).

    La densidad es una métrica clave para entender el estado del sistema.
    Valores altos (>0.7) indican bosques densos propensos a grandes incendios.
    Valores bajos (<0.3) indican terreno mayoritariamente vacío.

    Parámetros:
        cuadricula (np.ndarray): Estado actual de la cuadrícula.

    Retorna:
        float: Valor entre 0.0 (sin árboles) y 1.0 (todas las celdas son árboles).
    """
    total_celdas = cuadricula.size
    if total_celdas == 0:
        return 0.0
    numero_arboles = np.sum(cuadricula == ARBOL)
    return float(numero_arboles / total_celdas)


def actualizar_histograma(
    histograma: dict, tamaños_incendios: list[int]
) -> dict:
    """
    Actualiza el histograma acumulado de tamaños de incendio.

    El histograma cuenta cuántas veces ha ocurrido un incendio de cada tamaño.
    Es ACUMULATIVO: se mantiene a lo largo de toda la vida de la simulación.

    En el modelo Drossel-Schwabl, este histograma tiende a seguir una
    distribución de ley de potencia (power law), lo que es evidencia de
    criticalidad autoorganizada (SOC).

    Parámetros:
        histograma (dict): Diccionario existente {tamaño_como_string: conteo}.
                           Las claves son strings porque JSON no soporta claves enteras.
                           Ejemplo: {"1": 42, "3": 15, "12": 2}

        tamaños_incendios (list[int]): Lista de tamaños de incendios del paso actual.
                                       Ejemplo: [1, 3, 1] → hubo dos incendios de 1 celda
                                       y uno de 3 celdas.

    Retorna:
        dict: Nuevo diccionario con los conteos actualizados.
              Se devuelve un nuevo objeto (no se modifica el original).
    """
    resultado = dict(histograma)
    for tamaño in tamaños_incendios:
        clave = str(tamaño)
        resultado[clave] = resultado.get(clave, 0) + 1
    return resultado


# ═══════════════════════════════════════════════════════════════════════════
# ALIASES DE COMPATIBILIDAD
# ═══════════════════════════════════════════════════════════════════════════
# Estos alias mantienen compatibilidad con el código existente que usa
# los nombres originales en inglés (por ejemplo, views.py y models.py).

EMPTY = VACIA
TREE = ARBOL
FIRE = EN_LLAMAS

create_grid = crear_cuadricula
step = avanzar_paso
grid_to_list = cuadricula_a_lista
list_to_grid = lista_a_cuadricula
tree_density = calcular_densidad_arboles
update_histogram = actualizar_histograma
