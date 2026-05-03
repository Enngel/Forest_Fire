## Estructura del proyecto

A continuación se detalla la estructura principal del proyecto. Se requiere la inclusión de archivos de control de versiones y dependencias para garantizar las buenas prácticas y la reproducibilidad del entorno.

```text
forest-fire/
├── pyproject.toml              # Dependencias y metadatos (gestionados con uv)
├── uv.lock                     # Fichero de bloqueo de dependencias (generado tras la instalación)
├── .gitignore                  # Archivo de exclusiones (debe ignorar db.sqlite3, __pycache__/, .venv/, etc.)
├── manage.py
├── PREGUNTAS.md                # Documento con respuestas a cuestiones teóricas
├── forest_fire/
│   ├── settings.py
│   ├── urls.py
│   ├── views.py                # Endpoints documentados de la API
│   └── wsgi.py
└── simulation/
    ├── engine.py               # Lógica matemática y de simulación (independiente de Django)
    ├── weather.py              # Integración de la API de Open-Meteo (backend)
    ├── models.py               # Definición del modelo Simulation y persistencia
    ├── serializers.py          # Validaciones estructurales y de reglas de negocio (DRF)
    ├── urls.py
    ├── migrations/
    └── templates/
        └── simulation/
            └── index.html      # Cliente web SPA y lógica del Canvas
Nota: Se han omitido archivos generados automáticamente por entornos de desarrollo (como stubs o copias de seguridad de versiones anteriores) y bases de datos locales para mantener la integridad del repositorio.Instalación y ejecuciónRequisitos previosPython 3.11 o superiorGestor de paquetes y entornos uv instalado.Pasos de despliegue localBash# 1. Acceder al directorio del proyecto
cd forest_fire

# 2. Sincronizar e instalar dependencias (esto generará el archivo uv.lock)
uv sync

# 3. Aplicar migraciones para generar el esquema de base de datos local (db.sqlite3)
uv run python manage.py migrate

# 4. Arrancar el servidor de desarrollo
uv run python manage.py runserver
Una vez en ejecución, la interfaz gráfica del cliente estará disponible accediendo a [http://127.0.0.1:8000](http://127.0.0.1:8000) desde el navegador web.Endpoints de la APIMétodoRutaDescripciónPOST/api/simulations/Crea e inicializa una nueva simulación.GET/api/simulations/{id}/Devuelve el estado actual completo de la cuadrícula y sus parámetros.POST/api/simulations/{id}/step/Avanza el estado de la simulación un número N de pasos.PATCH/api/simulations/{id}/Modifica las probabilidades p (crecimiento) y/o f (ignición) en caliente.DELETE/api/simulations/{id}/Elimina la simulación especificada de la base de datos.GET/api/weather/?city={ciudad}Consulta condiciones climáticas y sugiere probabilidades p y f.Ejemplos de uso mediante cURL1. Crear una nueva simulaciónBashcurl -X POST http://localhost:8000/api/simulations/ \
  -H "Content-Type: application/json" \
  -d '{"size": 80, "p": 0.05, "f": 0.001}'
2. Avanzar 10 pasos en una simulación existenteBashcurl -X POST http://localhost:8000/api/simulations/{UUID}/step/ \
  -H "Content-Type: application/json" \
  -d '{"steps": 10}'
3. Obtener sugerencias de parámetros según el clima de una ciudadBashcurl "http://localhost:8000/api/weather/?city=Madrid"
Estados de la cuadrícula y representación visualLa cuadrícula de la simulación devuelve una matriz de valores numéricos que el cliente web interpreta mediante la API Canvas de la siguiente forma:ValorEstado LógicoRepresentación en Cliente (Color)0Celda vacíaNegro1Árbol intactoVerde2Árbol en llamasNaranjaStack TecnológicoBackend: Django 5 y Django REST Framework.Motor de Simulación: Python estándar y NumPy (para operaciones matriciales vectorizadas).Meteorología: Integración del lado del servidor con Open-Meteo (Geocoding API y Forecast API).Frontend: HTML5 Canvas y JavaScript nativo (Vanilla JS).Gestión de dependencias: uv gestionando pyproject.toml.