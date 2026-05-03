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

Sin embargo, esta elección tiene un coste concreto: cada paso de la simulación requiere un viaje de red completo (petición HTTP → servidor → base de datos → respuesta), lo que produce latencia visible especialmente en modo automático.

Para este proyecto se prioriza la persistencia y el estado compartido sobre la velocidad de respuesta,
lo que justifica el modelo servidor.


## Pregunta 3

**¿Qué ocurre con el tamaño medio de los incendios si aumentas `p` manteniendo `f` constante? ¿Y si mantienes constante el cociente `p/f` pero aumentas ambos valores proporcionalmente?**

### Aumentar `p` con `f` fijo

Al aumentar `p` sin tocar `f`, los árboles regeneran más rápido. La cuadrícula se vuelve más densa, lo que significa que cuando un rayo cae (con la misma probabilidad `f`), el fuego encuentra más combustible continuo y se propaga más lejos antes de detenerse. El tamaño promedio de los incendios aumenta y los incendios grandes se vuelven más frecuentes.

### Mantener `p/f` constante aumentando ambos proporcionalmente

El cociente `p/f` determina la relación entre la tasa de regeneración y los incendios. Por tanto Al aumentar ambos valores:

- Los ciclos de incendios ocurren mas rapido.
- El número de pasos para que el histograma converja hacia la ley de potencia se reduce.
- El tamaño medio de los incendios se mantiene similar pero los incendios son mas frecuentes.

### Datos observados: (Cuadrados con datos generados con claude a partir de datos proporcionados)

Escenario A — aumentar `p` con `f=0.001` fijo:

| p    | f     | Tamaño medio | Máximo | Incendios ≥10 celdas | Densidad árboles |
|------|-------|-------------|--------|----------------------|-----------------|
| 0.01 | 0.001 | 1.01        | 7      | 0                    | 0.328           |
| 0.05 | 0.001 | 1.05        | 12     | 23                   | 0.347           |
| 0.10 | 0.001 | 1.07        | 18     | 82                   | 0.381           |
| 0.20 | 0.001 | 1.09        | 24     | 227                  | 0.394           |

Al cuadruplicar `p` (de 0.05 a 0.20) el tamaño medio casi no varía (1.05 → 1.09),
pero el número de incendios grandes (≥10 celdas) se multiplica por 10 y el máximo
pasa de 12 a 24.

Escenario B — `p/f = 50` constante, aumentar ambos proporcionalmente:

| p    | f      | Tamaño medio | Máximo | Total incendios | Densidad árboles |
|------|--------|-------------|--------|-----------------|-----------------|
| 0.01 | 0.0002 | 1.01        | 9      | 124 545         | 0.383           |
| 0.05 | 0.001  | 1.04        | 12     | 559 183         | 0.387           |
| 0.10 | 0.002  | 1.07        | 15     | 1 042 133       | 0.373           |
| 0.20 | 0.004  | 1.12        | 20     | 1 847 775       | 0.368           |

Manteniendo el cociente `p/f = 50` el tamaño medio de incendio permanece casi
constante (1.01 → 1.12) y la densidad de árboles se estabiliza en torno a 0.37–0.39
independientemente de la escala. Lo que cambia mucho es el número total de
incendios: al pasar de p=0.01 a p=0.20 15 veces más incendios en
los mismos 2000 pasos porque los ciclos de crecimiento e ignición son 20 veces más
rápidos.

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

Alternativa 1: validar en el modelo (`models.py`).
El modelo `Simulacion` ya tiene definido:
```python
tamaño = models.IntegerField(
    validators=[MinValueValidator(20), MaxValueValidator(200)],
    ...
)
```

El modelo ya tiene los validators definidos, pero Django no los ejecuta automáticamente al guardar. Es decir, si alguien manda size=5, el objeto se crearía en la base de datos sin ningún error porque Django no comprueba los validators a menos que se le diga explícitamente. Habría que añadir un paso extra para que funcionase, y aun así el error que devolvería no sería un 400 Bad Request limpio como el que espera la API.

El serializer se ejecuta antes de que la vista toque la base de datos. Si `size` es inválido, DRF devuelve un `400 Bad Request` sin llegar a crear un objeto.

Alternativa 2: validar en la vista (views.py).
Se podría comprobar el valor de size al inicio del método post, antes de hacer nada más:
``
pythonsize = request.data.get("size")
if not isinstance(size, int) or not (20 <= size <= 200):
    return Response({"error": "..."}, status=400)
``
Funciona, pero el problema es que la vista debería encargarse solo de recibir la petición y devolver la respuesta, no de validar datos. Si más adelante otro endpoint también necesitase validar size, habría que copiar esa misma comprobación, lo que es mala práctica.


## Pregunta 5

**¿Qué ventaja tiene `uv` con `pyproject.toml` frente a `requirements.txt` con `pip freeze`?**

### El problema de `pip freeze`

`pip freeze` vuelca todas las dependencias del entorno activo sin distinguirlas, con versiones exactas.

### `pyproject.toml` con `uv`

`pyproject.toml` separa explícitamente:

- Dependencias directas (`dependencies`): las que el proyecto necesita (`django`, `djangorestframework`, `numpy`, `requests`). Se especifican con rangos permisivos (`>=5.0`), no versiones exactas.
- Dependencias transitivas: las que instala `uv` automáticamente para satisfacer las directas. Estas nunca se declaran a mano; `uv` las resuelve y las registra en `uv.lock`.

por ejemplo: al instalar `django>=5.0`, uv resuelve automáticamente que Django necesita `asgiref>=3.6` y `sqlparse>=0.3` como dependencias internas.

con `pip freeze`, en cambio, ese mismo entorno habría volcado `asgiref==3.11.1` junto a `django==5.2`, `numpy==2.2.5` y el resto mezclados en una lista plana sin ninguna distinción entre directas y transitivas.

Esto significa que si un compañero clona el repositorio y hace uv sync, obtendrá exactamente las mismas versiones de todo, incluidas las transitivas, mientras que con pip freeze no hay forma de saber qué paquetes eran necesarios directamente y cuáles llegaron como consecuencia de otros.
