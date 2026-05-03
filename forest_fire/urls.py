"""
Las rutas de la API son fijas según la especificación del pdf.
No se pueden modificar las rutas ni los métodos HTTP.
"""

from django.urls import path
from .views import (
    SimulationListCreateView,
    SimulationDetailView,
    SimulationStepView,
    WeatherView,
    IndexView,
)

urlpatterns = [

    # Cliente web
    path("", IndexView.as_view(), name="index"),

   # Simulaciones
    path(
        "api/simulations/",
        SimulationListCreateView.as_view(),
        name="simulation-list-create",
    ),
    path(
        "api/simulations/<uuid:pk>/",
        SimulationDetailView.as_view(),
        name="simulation-detail",
    ),
    path(
        "api/simulations/<uuid:pk>/step/",
        SimulationStepView.as_view(),
        name="simulation-step",
    ),

    # API del Tiempo meteorológico
    path(
        "api/weather/",
        WeatherView.as_view(),
        name="weather",
    ),
]
