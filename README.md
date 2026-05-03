# Simulacion de Incendios Forestales — Drossel-Schwabl

Servicio web para simular el modelo de incendios forestales de Drossel-Schwabl como API REST con Django REST Framework y cliente web con Canvas HTML5.

**Modulo:** Desarrollo Web en Entorno Servidor — UD4  
**RA:** RA7 (API REST) + RA9 (Cliente web + Open-Meteo)

---

## Estructura del proyecto

```
Forest_Fire/
├── pyproject.toml                  # Dependencias y metadatos (uv)
├── manage.py
├── PREGUNTAS.md                    # Preguntas de reflexion respondidas
├── forest_fire/
│   ├── settings.py
│   ├── urls.py                     # Rutas de todos los endpoints
│   ├── views.py                    # Endpoints documentados
│   └── wsgi.py
└── simulation/
    ├── engine.py                   # Logica pura de simulacion (sin Django)
    ├── weather.py                  # Integracion Open-Meteo
    ├── models.py                   # Modelo Simulacion
    ├── serializers.py              # Validaciones y serializacion DRF
    ├── migrations/
    └── templates/
        └── simulation/
            └── index.html          # Cliente web SPA
```

---

## Instalacion y ejecucion

### Requisitos previos

- Python 3.11 o superior
- [uv](https://docs.astral.sh/uv/) instalado

### Pasos

```bash
# Clonar el repositorio
git clone https://github.com/Enngel/Forest_Fire.git
cd Forest_Fire

# Instalar dependencias con uv
uv sync

# Aplicar migraciones
uv run python manage.py migrate

# Arrancar el servidor de desarrollo
uv run python manage.py runserver
```

Abre `http://127.0.0.1:8000` en el navegador para acceder al cliente web.

---

## Endpoints de la API

| Metodo | Ruta | Descripcion |
|--------|------|-------------|
| `POST` | `/api/simulations/` | Crea nueva simulacion |
| `GET` | `/api/simulations/{id}/` | Estado actual completo |
| `POST` | `/api/simulations/{id}/step/` | Avanza N pasos |
| `PATCH` | `/api/simulations/{id}/` | Modifica p y/o f en caliente |
| `DELETE` | `/api/simulations/{id}/` | Elimina la simulacion |
| `GET` | `/api/weather/?city={ciudad}` | Sugiere p y f segun el tiempo actual |

Todas las respuestas son JSON. Las respuestas de `GET /api/simulations/{id}/` y `POST /api/simulations/{id}/step/` incluyen: UUID, cuadricula serializada, parametros p y f, pasos ejecutados, densidad de arboles e histograma de incendios.

### Ejemplos de uso

```bash
# Crear simulacion
curl -X POST http://localhost:8000/api/simulations/ \
  -H "Content-Type: application/json" \
  -d '{"size": 80, "p": 0.05, "f": 0.001}'

# Avanzar 10 pasos
curl -X POST http://localhost:8000/api/simulations/{UUID}/step/ \
  -H "Content-Type: application/json" \
  -d '{"steps": 10}'

# Modificar p en caliente
curl -X PATCH http://localhost:8000/api/simulations/{UUID}/ \
  -H "Content-Type: application/json" \
  -d '{"p": 0.03}'

# Obtener parametros sugeridos segun el tiempo
curl "http://localhost:8000/api/weather/?city=Madrid"
```

---

## Estados de la cuadricula

| Valor | Estado | Color en Canvas |
|-------|--------|----------------|
| `0` | Vacia | Negro |
| `1` | Arbol | Verde |
| `2` | En llamas | Naranja |

---

## Tecnologias

- **Backend**: Django 5 + Django REST Framework
- **Simulacion**: NumPy (operaciones vectorizadas sobre la cuadricula)
- **Meteorologia**: Open-Meteo Geocoding API + Forecast API
- **Frontend**: HTML5 Canvas + JavaScript nativo (sin frameworks)
- **Gestion de entorno**: `uv` + `pyproject.toml`
