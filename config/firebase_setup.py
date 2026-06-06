"""
Inicialización de Firebase Admin SDK.
Carga credenciales desde variable de entorno (nunca desde archivo en repo).
"""
from __future__ import annotations

import json
import logging

import firebase_admin
from firebase_admin import credentials, firestore

from config.settings import get_settings

logger = logging.getLogger(__name__)
_db_client: firestore.Client | None = None


def initialize_firebase() -> None:
    """
    Inicializa la app Firebase si aún no fue inicializada.
    Las credenciales se cargan desde la variable de entorno
    FIREBASE_CREDENTIALS_JSON (contenido JSON completo).
    Lanza RuntimeError si las credenciales son inválidas.
    """
    if firebase_admin._apps:
        logger.debug("Firebase ya inicializado — omitiendo")
        return

    settings = get_settings()

    try:
        cred_dict = json.loads(settings.FIREBASE_CREDENTIALS_JSON)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "FIREBASE_CREDENTIALS_JSON no es JSON válido. "
            "Verificá que el valor en .env sea el contenido completo del archivo "
            "de credenciales de servicio."
        ) from exc

    cred = credentials.Certificate(cred_dict)
    firebase_admin.initialize_app(cred, {"projectId": settings.FIREBASE_PROJECT_ID})
    logger.info("Firebase App inicializada — proyecto: %s", settings.FIREBASE_PROJECT_ID)


def get_firestore_client() -> firestore.Client:
    """
    Retorna el cliente Firestore (singleton).
    Debe llamarse después de initialize_firebase().
    """
    global _db_client
    if _db_client is None:
        _db_client = firestore.client()
    return _db_client
