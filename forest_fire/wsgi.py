"""
wsgi.py — Punto de entrada WSGI para el proyecto forest_fire.

WSGI (Web Server Gateway Interface) es el estándar de Python para que
servidores web (como Gunicorn o el servidor de desarrollo de Django)
se comuniquen con aplicaciones web escritas en Python.

Este archivo expone la variable `application`, que es el objeto callable
que el servidor web invoca para cada petición HTTP entrante.

En desarrollo se usa con `python manage.py runserver`.
En producción se usaría con un servidor WSGI como Gunicorn:
    gunicorn forest_fire.wsgi:application
"""

import os
from django.core.wsgi import get_wsgi_application

# Establece la configuración de Django por defecto.
# La variable de entorno DJANGO_SETTINGS_MODULE indica a Django
# qué archivo de configuración usar (forest_fire/settings.py).
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "forest_fire.settings")

# Crea la aplicación WSGI que el servidor web usará para despachar peticiones.
application = get_wsgi_application()
