"""
ThrottlingMiddleware — Limita la velocidad de mensajes por usuario.
Protege contra flood y abuso (OWASP A04 — Insecure Design).
"""
from __future__ import annotations

import time
import logging
from collections import defaultdict
from typing import Any, Callable, Awaitable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

logger = logging.getLogger(__name__)


class ThrottlingMiddleware(BaseMiddleware):
    """
    Rate limiting por usuario usando ventana deslizante.
    Si el usuario envía mensajes más rápido que rate_limit (segundos),
    el mensaje se descarta silenciosamente y se logea el evento.
    """

    def __init__(self, rate_limit: float = 1.0) -> None:
        """
        Args:
            rate_limit: Mínimo intervalo en segundos entre mensajes del mismo usuario.
        """
        self._rate_limit = rate_limit
        self._last_seen: dict[int, float] = defaultdict(float)

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        # Extraer user_id de forma segura
        user = getattr(event, "from_user", None)
        if user is None:
            return await handler(event, data)

        user_id = user.id
        now = time.monotonic()
        last = self._last_seen[user_id]

        if now - last < self._rate_limit:
            # Flood detectado — descartar silenciosamente
            logger.debug("Throttle aplicado — user_id hash: %s", hash(user_id))
            return None

        self._last_seen[user_id] = now
        return await handler(event, data)
