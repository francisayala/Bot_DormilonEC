"""
PaymentHandler — Maneja /mis_pedidos y confirmación de entrega por el cliente.
"""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from repositories.firebase_repository import FirebaseRepository
from repositories.sheets_repository import SheetsRepository
from services import ClientService, InventoryService, OrderService
from services.notification_service import NotificationService

logger = logging.getLogger(__name__)
router = Router(name="payment")

_repo = FirebaseRepository()
_sheets = SheetsRepository()
_inventory = InventoryService(_repo)
_order_service = OrderService(_repo, _sheets, _inventory)
_client_service = ClientService(_repo, _sheets)


# ── /mis_pedidos ───────────────────────────────────────────────────────────────

@router.message(F.text == "📦 Mis Pedidos")
@router.message(Command("mis_pedidos"))
async def cmd_my_orders(message: Message) -> None:
    """Muestra información de soporte y cómo consultar pedidos."""
    await message.answer(
        "📦 <b>Mis Pedidos</b>\n\n"
        "Para consultar el estado de tu pedido, enviá el ID que recibiste "
        "al confirmar tu compra.\n\n"
        "Formato: <code>LH-YYYYMMDD-XXXXXX</code>\n\n"
        "También podés escribirnos por soporte. 📞"
    )


# ── Confirmación de entrega por el cliente ────────────────────────────────────

@router.callback_query(F.data.startswith("delivered:"))
async def confirm_delivery(callback: CallbackQuery) -> None:
    """El cliente confirma que recibió su pedido."""
    order_id = callback.data.split(":")[1]
    _order_service.mark_delivered(order_id)
    await callback.answer("¡Gracias por confirmar!")
    await callback.message.answer(
        "🎉 <b>¡Gracias por tu compra!</b>\n\n"
        "Esperamos que tus sábanas sean de tu agrado. "
        "Si tenés algún comentario, escribinos. ¡Hasta pronto! 🛏️"
    )
    logger.info("Entrega confirmada por cliente — pedido: %s", order_id)
