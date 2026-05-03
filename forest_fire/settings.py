"""
 settings para el proyecto.
"""

from pathlib import Path

# Calcula la ruta del directorio base del proyecto (la carpeta principal)
BASE_DIR = Path(__file__).resolve().parent.parent

# Clave secreta para la seguridad de Django.
SECRET_KEY = "django-insecure-forest_fire-dev-key-change-in-production"

# Activa el modo depuración (muestra errores detallados).
DEBUG = True

# Permite que la app responda a peticiones de cualquier dominio/IP (solo para desarrollo).
ALLOWED_HOSTS = ["*"]

# Aplicaciones instaladas
INSTALLED_APPS = [
    "django.contrib.contenttypes", # Tipos de contenido
    "django.contrib.auth",         # Autenticación de usuarios
    "django.contrib.staticfiles",  # archivos estáticos (CSS, JS, imágenes)
    "rest_framework",              # Django REST Framework
    "simulation",                  # (el simulador)
]

# Capas intermedias de seguridad y procesamiento de peticiones.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",          # Mejoras básicas de seguridad
    "django.middleware.common.CommonMiddleware",              # Operaciones comunes (como redirigir URLs)
    "django.middleware.clickjacking.XFrameOptionsMiddleware", # Protección contra ataques clickjacking
]

# Archivo principal donde Django buscará las rutas (URLs) de la web.
ROOT_URLCONF = "forest_fire.urls"

# Configuración de cómo Django maneja y carga las vistas HTML (plantillas).
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],            # Carpetas adicionales para buscar HTML
        "APP_DIRS": True,      # Permite buscar HTML dentro de las carpetas de las apps
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

# Punto de conexión para el servidor web.
WSGI_APPLICATION = "forest_fire.wsgi.application"

# Configuración de la base de datos.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3", # El archivo se creará en la raíz del proyecto
    }
}

# URL base para acceder a los recursos estáticos desde el navegador web.
STATIC_URL = "static/"

# Tipo de dato por defecto para los identificadores (IDs) automáticos de la base de datos.
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Configuración específica
REST_FRAMEWORK = {
    # Fuerza a la API a devolver las respuestas únicamente en formato JSON.
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    # Fuerza a la API a aceptar únicamente peticiones enviadas en formato JSON.
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
}