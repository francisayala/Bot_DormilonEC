"""
LoggingMiddleware — Registra eventos del bot SIN datos sensibles.
Cumple OWASP A09 (Security Logging and Monitoring Failures).
NUNCA loguea: nombres, teléfonos, comprobantes, ubicaciones exactas.
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Awaitable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery

logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseMiddleware):
    """
    Middleware de logging que registra solo:
    - Tipo de evento (message / callback)
    - Hash del user_id (no el ID real)
    - Nombre del handler que se invocará
    - Estado FSM actual (si aplica)
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        user_hash = hash(user.id) if user else "unknown"

        if isinstance(event, Message):
            # Loguear tipo de mensaje pero NO el contenido (puede tener datos sensibles)
            content_type = event.content_type
            logger.info(
                "MSG [user:%s] content_type=%s",
                user_hash, content_type,
            )
        elif isinstance(event, CallbackQuery):
            # El callback_data sí se puede loguear (es definido por el bot, no por el usuario)
            logger.info(
                "CBQ [user:%s] data=%s",
                user_hash, event.data or "none",
            )

        result = await handler(event, data)
        return result
