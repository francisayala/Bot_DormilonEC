"""
SheetsRepository — Backup automático en Google Sheets.
Cada venta confirmada se registra en la hoja correspondiente.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime

import gspread
from google.oauth2.service_account import Credentials

from config.settings import get_settings
from models import Order

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

# Nombres de las pestañas en Google Sheets
SHEET_VENTAS = "Ventas"
SHEET_CLIENTES = "Clientes"
SHEET_INVENTARIO = "Inventario"


class SheetsRepository:
    """
    Repositorio de Google Sheets para backup de datos de ventas.
    Si las credenciales no están configuradas, los métodos fallan silenciosamente
    (log warning) para no interrumpir el flujo principal del bot.
    """

    def __init__(self) -> None:
        self._client: gspread.Client | None = None
        self._spreadsheet: gspread.Spreadsheet | None = None

    def _get_client(self) -> gspread.Client | None:
        """Inicializa el cliente de Sheets de forma lazy."""
        if self._client is not None:
            return self._client
        settings = get_settings()
        if not settings.GOOGLE_SHEETS_CREDENTIALS_JSON:
            logger.warning("GOOGLE_SHEETS_CREDENTIALS_JSON no configurado — backup deshabilitado")
            return None
        try:
            cred_dict = json.loads(settings.GOOGLE_SHEETS_CREDENTIALS_JSON)
            creds = Credentials.from_service_account_info(cred_dict, scopes=SCOPES)
            self._client = gspread.authorize(creds)
            return self._client
        except Exception as exc:
            logger.error("No se pudo inicializar Google Sheets: %s", exc)
            return None

    def _get_sheet(self, tab_name: str) -> gspread.Worksheet | None:
        """Retorna una pestaña específica del spreadsheet."""
        client = self._get_client()
        if not client:
            return None
        settings = get_settings()
        if not settings.GOOGLE_SHEETS_ID:
            return None
        try:
            if self._spreadsheet is None:
                self._spreadsheet = client.open_by_key(settings.GOOGLE_SHEETS_ID)
            return self._spreadsheet.worksheet(tab_name)
        except gspread.exceptions.WorksheetNotFound:
            logger.warning("Pestaña '%s' no encontrada en Google Sheets", tab_name)
            return None
        except Exception as exc:
            logger.error("Error accediendo a Google Sheets: %s", exc)
            return None

    def backup_order(self, order: Order) -> bool:
        """
        Registra una venta en la pestaña 'Ventas'.
        Retorna True si tuvo éxito, False si falló (sin lanzar excepción).
        """
        sheet = self._get_sheet(SHEET_VENTAS)
        if not sheet:
            return False
        try:
            row = [
                datetime.utcnow().strftime("%Y-%m-%d %H:%M"),
                order.id,
                order.client_name,
                order.client_phone,
                order.item.product_name,
                order.item.quantity,
                order.item.unit_price,
                order.item.subtotal,
                order.shipping_cost,
                order.total,
                order.item.unit_cost * order.item.quantity,
                order.item.gross_margin,
                order.commission,
                order.net_profit,
                order.payment_method.value,
                order.delivery_type.value,
                order.bodega,
                order.vendedora_name or "—",
                order.status.value,
            ]
            sheet.append_row(row, value_input_option="USER_ENTERED")
            logger.info("Venta %s respaldada en Google Sheets", order.id)
            return True
        except Exception as exc:
            logger.error("Error al respaldar venta en Sheets: %s", exc)
            return False

    def backup_client(self, telegram_id: int, name: str, phone: str, bodega: str) -> bool:
        """Registra o actualiza un cliente en la pestaña 'Clientes'."""
        sheet = self._get_sheet(SHEET_CLIENTES)
        if not sheet:
            return False
        try:
            row = [
                datetime.utcnow().strftime("%Y-%m-%d"),
                str(telegram_id),  # No loguear ID real — solo para el spreadsheet interno
                name,
                phone,
                bodega,
            ]
            sheet.append_row(row, value_input_option="USER_ENTERED")
            return True
        except Exception as exc:
            logger.error("Error al respaldar cliente en Sheets: %s", exc)
            return False
