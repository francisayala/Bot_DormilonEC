"""
NotificationService — Envío de alertas a grupos de Telegram.
Responsabilidad: notificar a admins y bodegas sobre eventos del negocio.
"""
from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from config.settings import get_settings
from models import Order
from utils.formatters import fmt_admin_order_alert, fmt_bodega_dispatch_alert, fmt_order_status_update

logger = logging.getLogger(__name__)


class NotificationService:
    """Envía mensajes de notificación a los canales/grupos configurados."""

    def __init__(self, bot: Bot) -> None:
        self._bot = bot
        self._settings = get_settings()

    async def notify_admins_new_receipt(self, order: Order) -> None:
        """
        Notifica a todos los admins cuando un cliente sube comprobante.
        Envía el texto de alerta seguido del comprobante (foto).
        """
        alert_text = fmt_admin_order_alert(order)
        for admin_id in self._settings.admin_ids:
            await self._safe_send_message(admin_id, alert_text)
            # Enviar el comprobante para que el admin lo vea en el mismo chat
            if order.receipt_file_id:
                await self._safe_send_photo(admin_id, order.receipt_file_id, order.id)

    async def notify_bodega_dispatch(self, order: Order) -> None:
        """Notifica a la bodega asignada para que prepare el despacho."""
        chat_id = self._settings.bodega_chat_ids.get(order.bodega)
        if not chat_id:
            logger.warning("No hay chat_id configurado para bodega: %s", order.bodega)
            return
        text = fmt_bodega_dispatch_alert(order)
        await self._safe_send_message(int(chat_id), text)

    async def notify_client_status_update(self, order: Order) -> None:
        """Notifica al cliente sobre el cambio de estado de su pedido."""
        text = fmt_order_status_update(order)
        await self._safe_send_message(order.client_telegram_id, text)

    async def _safe_send_message(self, chat_id: int, text: str) -> None:
        """Envía un mensaje con manejo seguro de errores."""
        try:
            await self._bot.send_message(chat_id=chat_id, text=text)
        except TelegramForbiddenError:
            logger.warning("Bot bloqueado por usuario — no se pudo notificar")
        except TelegramBadRequest as exc:
            logger.error("Error enviando mensaje: %s", exc)
        except Exception as exc:
            logger.error("Error inesperado enviando mensaje: %s", exc)

    async def _safe_send_photo(self, chat_id: int, file_id: str, caption: str) -> None:
        """Reenvía un comprobante como foto."""
        try:
            await self._bot.send_photo(
                chat_id=chat_id,
                photo=file_id,
                caption=f"Comprobante pedido: {caption}",
            )
        except Exception as exc:
            logger.error("Error reenviando comprobante: %s", exc)
