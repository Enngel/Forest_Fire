"""
apps.py — Configuración de la aplicación Django "simulation".

Django utiliza este archivo para registrar la aplicación en el sistema
de aplicaciones (INSTALLED_APPS). Define el nombre interno y etiquetas
que se muestran en el panel de administración.
"""

from django.apps import AppConfig


class SimulationConfig(AppConfig):
    """
    Configuración de la app 'simulation'.

    Atributos:
        default_auto_field: Tipo de campo automático para claves primarias
                            cuando no se especifica uno explícitamente.
                            Usamos BigAutoField (entero de 64 bits) que es
                            el estándar moderno de Django.
        name:               Nombre del paquete Python de la app. Django lo usa
                            internamente para importaciones y rutas.
        verbose_name:       Nombre legible que se muestra en el admin de Django.
    """
    default_auto_field = "django.db.models.BigAutoField"
    name = "simulation"
    verbose_name = "Simulación de Incendios Forestales"
