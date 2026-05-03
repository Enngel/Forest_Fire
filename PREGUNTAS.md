# PREGUNTAS.md — Reflexiones sobre el proyecto

## Pregunta 1

**El endpoint `/api/simulations/{id}/step/` usa POST en lugar de GET, aunque podría parecer que solo "lee" el siguiente estado. Explica por qué POST es la elección correcta según la semántica HTTP. ¿Qué propiedad de GET se viola si lo implementaras con ese método?**

`/api/simulations/{id}/step/` modfica el servidor en cada llamada, hace que avance la cuadrícula, incrementando `simulation.steps` y actualizando 'simulation.fire_histogram', Por tanto, POST es la elección correcta.

Si se implementara con GET se violarían:

1. Seguridad: un método seguro no debe tener efectos secundarios observables en el servidor. Cada llamada a `step` escribe en la base de datos.

2. Idempotencia: GET debe ser idempotente (N llamadas idénticas ≡ 1 llamada). El endpoint `step` es lo contrario: ejecutarlo dos veces produce un estado diferente al de ejecutarlo una sola vez, porque se avanzan el doble de pasos.

---

## Pregunta 2

**¿Dónde debería vivir el estado y por qué?**

Depende de las preferencias.

En este caso, elegimos el servidor porque asi se mantiene la persistencia de datos, ya que el estado sobrevive a reecargas de la pagina, cierres de pestaña, etc...
Además, la validacion de los datos ocurre en el servidor, lo que impide manipulaciones extrañas por parte del cliente, por ultimo los datos crecen paso a paso en el servidor y varios clientes, usando el mismo uuid, pueden ver la misma simulacion.

Si se hiciese en el cliente, como en el video de Veritasium, hay menos latencia, cada cliente es autonomo(o independiente) por tanto la escalabilidad no es algo importante y no se requiere base de datos.

## Pregunta 3

**¿Qué ocurre con el tamaño medio de los incendios si aumentas `p` manteniendo `f` constante? ¿Y si mantienes constante el cociente `p/f` pero aumentas ambos valores proporcionalmente?**

### Aumentar `p` con `f` fijo

Al aumentar `p` sin tocar `f`, los árboles regeneran más rápido. La cuadrícula se vuelve más densa, lo que significa que cuando un rayo cae (con la misma probabilidad `f`), el fuego encuentra más combustible continuo y se propaga más lejos antes de detenerse. El tamaño promedio de los incendios aumenta y los incendios grandes se vuelven más frecuentes.

### Mantener `p/f` constante aumentando ambos proporcionalmente

El cociente `p/f` determina la relación entre la tasa de regeneración y los incendios. Por tanto Al aumentar ambos valores:

- Los ciclos de incendios ocurren mas rapido.
- El número de pasos para que el histograma converja hacia la ley de potencia se reduce.
- El tamaño medio de los incendios se mantiene similar pero los incendios son mas frecuentes.
---

## Pregunta 4

**¿Dónde validaste el parámetro `size` y por qué elegiste ese lugar?**

La validación de `size` se hace en `SimulationCreateSerializer` (`serializers.py`):

```python
size = serializers.IntegerField(
    min_value=20,
    max_value=200,
    help_text="Lado de la cuadrícula cuadrada. Rango válido: [20, 200].",
)
```

El serializer se ejecuta antes de que la vista toque la base de datos. Si `size` es inválido, DRF devuelve un `400 Bad Request` sin llegar a crear un objeto.
## Pregunta 5

**¿Qué ventaja tiene `uv` con `pyproject.toml` frente a `requirements.txt` con `pip freeze`?**

### El problema de `pip freeze`

`pip freeze` vuelca todas las dependencias del entorno activo sin distinguirlas, con versiones exactas.

### `pyproject.toml` con `uv`

`pyproject.toml` separa explícitamente:

- Dependencias directas (`dependencies`): las que el proyecto necesita (`django`, `djangorestframework`, `numpy`, `requests`). Se especifican con rangos permisivos (`>=5.0`), no versiones exactas.
- Dependencias transitivas: las que instala `uv` automáticamente para satisfacer las directas. Estas nunca se declaran a mano; `uv` las resuelve y las registra en `uv.lock`.