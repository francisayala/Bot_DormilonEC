"""
Validadores y saneadores de entradas de usuario.
Principio: nunca confiar en datos sin validar provenientes del bot.
Cubre OWASP A03 (Injection) y A04 (Insecure Design).
"""
from __future__ import annotations

import re
import unicodedata


# ── Constantes de validación ───────────────────────────────────────────────────
NAME_MAX_LEN: int = 80
PHONE_MAX_LEN: int = 20
ADDRESS_MAX_LEN: int = 200
NOTES_MAX_LEN: int = 500
MIN_QUANTITY: int = 1
MAX_QUANTITY: int = 50

# Solo letras (incluyendo acentos y ñ), espacios y guiones
_NAME_RE = re.compile(r"^[\w\s\-'áéíóúÁÉÍÓÚñÑüÜ]+$", re.UNICODE)
# Teléfonos Ecuador: +593XXXXXXXXX o 09XXXXXXXX
_PHONE_RE = re.compile(r"^\+?[\d\s\-\(\)]{7,20}$")


def sanitize_text(value: str) -> str:
    """
    Elimina caracteres de control y normaliza espacios.
    No elimina caracteres válidos del idioma.
    """
    # Normalizar unicode (NFC)
    value = unicodedata.normalize("NFC", value)
    # Eliminar caracteres de control (excepto newline/tab)
    value = "".join(
        ch for ch in value
        if unicodedata.category(ch)[0] != "C" or ch in ("\n", "\t")
    )
    # Colapsar espacios múltiples en uno
    return " ".join(value.split())


def validate_name(name: str) -> tuple[bool, str]:
    """
    Valida nombre completo.
    Retorna (es_valido, mensaje_error).
    """
    clean = sanitize_text(name)
    if len(clean) < 2:
        return False, "El nombre debe tener al menos 2 caracteres."
    if len(clean) > NAME_MAX_LEN:
        return False, f"El nombre no puede superar {NAME_MAX_LEN} caracteres."
    if not _NAME_RE.match(clean):
        return False, "El nombre contiene caracteres no permitidos."
    return True, ""


def validate_phone(phone: str) -> tuple[bool, str]:
    """
    Valida número de teléfono (formato Ecuador o internacional).
    """
    clean = sanitize_text(phone)
    digits_only = re.sub(r"[\s\-\(\)\+]", "", clean)
    if not digits_only.isdigit():
        return False, "El teléfono solo debe contener números."
    if len(digits_only) < 7 or len(digits_only) > 15:
        return False, "El número de teléfono no es válido."
    return True, ""


def validate_quantity(raw: str) -> tuple[bool, int, str]:
    """
    Valida cantidad de productos.
    Retorna (es_valido, cantidad_int, mensaje_error).
    """
    clean = sanitize_text(raw)
    if not clean.isdigit():
        return False, 0, "La cantidad debe ser un número entero positivo."
    qty = int(clean)
    if qty < MIN_QUANTITY:
        return False, 0, f"La cantidad mínima es {MIN_QUANTITY}."
    if qty > MAX_QUANTITY:
        return False, 0, f"La cantidad máxima por pedido es {MAX_QUANTITY}."
    return True, qty, ""


def validate_address(address: str) -> tuple[bool, str]:
    """Valida dirección de entrega."""
    clean = sanitize_text(address)
    if len(clean) < 10:
        return False, "La dirección es muy corta. Incluí calle, número y referencia."
    if len(clean) > ADDRESS_MAX_LEN:
        return False, f"La dirección no puede superar {ADDRESS_MAX_LEN} caracteres."
    return True, ""


def validate_location(latitude: float, longitude: float) -> tuple[bool, str]:
    """
    Valida que las coordenadas estén en rangos válidos globales
    y aproximadamente en Ecuador.
    """
    if not (-90 <= latitude <= 90):
        return False, "Latitud fuera de rango."
    if not (-180 <= longitude <= 180):
        return False, "Longitud fuera de rango."
    # Bounding box aproximado de Ecuador continental
    # Lat: -5.0 a 1.5 | Lng: -81.0 a -75.0
    if not (-5.5 <= latitude <= 2.0 and -82.0 <= longitude <= -74.0):
        return False, (
            "La ubicación parece estar fuera de Ecuador. "
            "Por favor compartí tu ubicación real."
        )
    return True, ""


def validate_telegram_file_id(file_id: str) -> bool:
    """Valida que el file_id de Telegram tenga formato básico esperado."""
    return bool(file_id) and len(file_id) > 10 and " " not in file_id
