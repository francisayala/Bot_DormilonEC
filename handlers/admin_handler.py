"""
AdminHandler — Panel de administración para verificar pagos y gestionar pedidos.
Solo accesible para telegram_ids en la lista ADMIN_TELEGRAM_IDS.
"""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config.settings import get_settings
from fsm.states import AdminStates
from keyboards import admin_pending_orders_keyboard, admin_verify_payment_keyboard
from repositories.firebase_repository import FirebaseRepository
from repositories.sheets_repository import SheetsRepository
from services import InventoryService, OrderService
from services.notification_service import NotificationService
from utils.formatters import fmt_order_summary

logger = logging.getLogger(__name__)
router = Router(name="admin")

_repo = FirebaseRepository()
_sheets = SheetsRepository()
_inventory = InventoryService(_repo)
_order_service = OrderService(_repo, _sheets, _inventory)


# ── Filtro de acceso admin ─────────────────────────────────────────────────────

def _is_admin(telegram_id: int) -> bool:
    """Verifica si el usuario es administrador."""
    return telegram_id in get_settings().admin_ids


async def _deny_access(message: Message) -> None:
    await message.answer("⛔ Acceso denegado.")


# ── /admin — Panel principal ───────────────────────────────────────────────────

@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    """Panel de administración."""
    if not _is_admin(message.from_user.id):
        await _deny_access(message)
        return
    await state.clear()
    await message.answer(
        "🔐 <b>Panel de Administración</b>\n\n"
        "Comandos disponibles:\n"
        "📋 /pendientes — Ver pedidos con comprobante pendiente\n"
        "📦 /despachar — Marcar pedido como enviado\n"
        "📊 /resumen — Resumen del día\n"
        "🛏 /stock — Ver stock por bodega"
    )


# ── /pendientes — Pedidos por verificar ───────────────────────────────────────

@router.message(Command("pendientes"))
async def cmd_pending(message: Message) -> None:
    """Lista pedidos con comprobante subido y pendientes de verificación."""
    if not _is_admin(message.from_user.id):
        await _deny_access(message)
        return

    orders = _order_service.get_pending_verification()
    if not orders:
        await message.answer("✅ No hay pedidos pendientes de verificación.")
        return

    await message.answer(
        f"📋 <b>{len(orders)} pedido(s) pendiente(s) de verificación:</b>\n"
        "Tocá uno para revisar el comprobante:",
        reply_markup=admin_pending_orders_keyboard(orders),
    )


# ── Revisar pedido específico ─────────────────────────────────────────────────

@router.callback_query(F.data.startswith("admin_review:"))
async def admin_review_order(callback: CallbackQuery, state: FSMContext) -> None:
    """Muestra detalles del pedido y el comprobante para revisión."""
    if not _is_admin(callback.from_user.id):
        await callback.answer("⛔ Sin acceso", show_alert=True)
        return

    order_id = callback.data.split(":")[1]
    order = _order_service.get_order(order_id)

    if not order:
        await callback.answer("❌ Pedido no encontrado", show_alert=True)
        return

    await callback.answer()
    summary = fmt_order_summary(order)

    # Mostrar resumen del pedido
    await callback.message.answer(
        f"🔍 <b>Revisión de pedido</b>\n\n{summary}",
        reply_markup=admin_verify_payment_keyboard(order_id),
    )

    # Reenviar el comprobante si existe
    if order.receipt_file_id:
        await callback.message.answer_photo(
            photo=order.receipt_file_id,
            caption=f"📎 Comprobante del pedido <code>{order_id}</code>",
        )
    else:
        await callback.message.answer("⚠️ No se encontró el comprobante adjunto.")

    await state.update_data(reviewing_order_id=order_id)
    await state.set_state(AdminStates.verifying_payment)


# ── Aprobar pago ──────────────────────────────────────────────────────────────

@router.callback_query(
    StateFilter(AdminStates.verifying_payment),
    F.data.startswith("admin_approve:"),
)
async def admin_approve_payment(callback: CallbackQuery, state: FSMContext) -> None:
    """Admin aprueba el comprobante. Activa despacho y notifica al cliente."""
    if not _is_admin(callback.from_user.id):
        await callback.answer("⛔ Sin acceso", show_alert=True)
        return

    order_id = callback.data.split(":")[1]
    order = _order_service.confirm_payment(order_id, callback.from_user.id)

    if not order:
        await callback.answer("❌ Error procesando el pedido", show_alert=True)
        return

    await callback.answer("✅ Pago aprobado")
    await state.clear()

    await callback.message.answer(
        f"✅ <b>Pago verificado</b> para pedido <code>{order_id}</code>\n"
        f"📦 Notificando a bodega <b>{order.bodega}</b> para despacho..."
    )

    # Notificar bodega y cliente
    notification = NotificationService(callback.bot)
    await notification.notify_bodega_dispatch(order)
    await notification.notify_client_status_update(order)

    logger.info("Pago aprobado — pedido: %s", order_id)


# ── Rechazar pago ─────────────────────────────────────────────────────────────

@router.callback_query(
    StateFilter(AdminStates.verifying_payment),
    F.data.startswith("admin_reject:"),
)
async def admin_reject_payment(callback: CallbackQuery, state: FSMContext) -> None:
    """Admin rechaza el comprobante. Cancela el pedido y notifica al cliente."""
    if not _is_admin(callback.from_user.id):
        await callback.answer("⛔ Sin acceso", show_alert=True)
        return

    order_id = callback.data.split(":")[1]
    order = _order_service.reject_payment(order_id, callback.from_user.id)

    await callback.answer("❌ Pago rechazado")
    await state.clear()

    await callback.message.answer(
        f"❌ <b>Pago rechazado</b> para pedido <code>{order_id}</code>\n"
        "El cliente será notificado."
    )

    if order:
        notification = NotificationService(callback.bot)
        await notification.notify_client_status_update(order)

    logger.info("Pago rechazado — pedido: %s", order_id)


# ── /despachar — Marcar como enviado ─────────────────────────────────────────

@router.message(Command("despachar"))
async def cmd_dispatch(message: Message, state: FSMContext) -> None:
    """Inicia el flujo para marcar un pedido como enviado con número de guía."""
    if not _is_admin(message.from_user.id):
        await _deny_access(message)
        return
    await message.answer(
        "📦 Enviá el <b>ID del pedido</b> a despachar:\n"
        "<i>(Ej: LH-20240315-ABC123)</i>"
    )
    await state.set_state(AdminStates.entering_tracking_number)


@router.message(StateFilter(AdminStates.entering_tracking_number), F.text)
async def enter_dispatch_info(message: Message, state: FSMContext) -> None:
    """Recibe ID de pedido o número de guía."""
    data = await state.get_data()

    if "dispatch_order_id" not in data:
        # Primer mensaje: ID del pedido
        order_id = message.text.strip().upper()
        order = _order_service.get_order(order_id)
        if not order:
            await message.answer(f"❌ Pedido <code>{order_id}</code> no encontrado.")
            await state.clear()
            return
        await state.update_data(dispatch_order_id=order_id)
        await message.answer(
            f"📋 Pedido: <b>{order.item.product_name}</b> → {order.client_name}\n\n"
            "Enviá el <b>número de guía Servientrega</b> (o /sin_guia si es retiro):"
        )
        return

    # Segundo mensaje: número de guía
    order_id = data["dispatch_order_id"]
    tracking = "" if message.text.strip() == "/sin_guia" else message.text.strip()
    order = _order_service.mark_dispatched(order_id, tracking)
    await state.clear()

    tracking_text = f"\n📋 Guía: <code>{tracking}</code>" if tracking else ""
    await message.answer(f"✅ Pedido <code>{order_id}</code> marcado como enviado.{tracking_text}")

    if order:
        notification = NotificationService(message.bot)
        await notification.notify_client_status_update(order)


# ── /stock — Ver stock rápido ─────────────────────────────────────────────────

@router.message(Command("stock"))
async def cmd_stock(message: Message) -> None:
    """Muestra el stock actual por bodega."""
    if not _is_admin(message.from_user.id):
        await _deny_access(message)
        return

    products = _inventory.get_available_products()
    if not products:
        await message.answer("❌ No hay productos en el catálogo.")
        return

    lines = ["📦 <b>Stock actual por bodega:</b>\n"]
    for p in products:
        lines.append(
            f"🛏 <b>{p.name}</b>\n"
            f"   Casa 1: {p.stock_casa1} | Casa 2: {p.stock_casa2} | Casa 3: {p.stock_casa3}\n"
            f"   Total: <b>{p.total_stock}</b> uds.\n"
        )
    await message.answer("\n".join(lines))
