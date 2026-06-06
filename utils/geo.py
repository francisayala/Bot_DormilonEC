"""
Utilidades geográficas: cálculo de distancia Haversine para
encontrar la bodega más cercana a la ubicación del cliente.
"""
from __future__ import annotations

import math


EARTH_RADIUS_KM: float = 6371.0


def haversine_distance(
    lat1: float, lng1: float,
    lat2: float, lng2: float,
) -> float:
    """
    Calcula la distancia en kilómetros entre dos puntos geográficos
    usando la fórmula de Haversine.

    Args:
        lat1, lng1: Coordenadas del punto A (decimal degrees).
        lat2, lng2: Coordenadas del punto B (decimal degrees).

    Returns:
        Distancia en kilómetros (float).
    """
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlng / 2) ** 2
    )
    c = 2 * math.asin(math.sqrt(a))
    return EARTH_RADIUS_KM * c


def find_nearest_bodega(
    client_lat: float,
    client_lng: float,
    bodega_coordinates: dict[str, tuple[float, float]],
) -> tuple[str, float]:
    """
    Encuentra la bodega más cercana a la ubicación del cliente.

    Args:
        client_lat: Latitud del cliente.
        client_lng: Longitud del cliente.
        bodega_coordinates: Diccionario {nombre_bodega: (lat, lng)}.

    Returns:
        Tupla (nombre_bodega_mas_cercana, distancia_km).

    Raises:
        ValueError: Si el diccionario de bodegas está vacío.
    """
    if not bodega_coordinates:
        raise ValueError("No hay bodegas configuradas")

    nearest = min(
        bodega_coordinates.items(),
        key=lambda item: haversine_distance(
            client_lat, client_lng,
            item[1][0], item[1][1],
        ),
    )
    name, (lat, lng) = nearest
    distance = haversine_distance(client_lat, client_lng, lat, lng)
    return name, round(distance, 2)
