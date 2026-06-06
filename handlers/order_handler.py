"""
OrderHandler + CatalogHandler — Flujo completo de pedido.
FSM: selección de producto → cantidad → entrega → pago → comprobante.
"""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from fsm.states import OrderStates
from keyboards import (
    cancel_keyboard, catalog_keyboard, confirm_order_keyboard,
    delivery_keyboard, payment_keyboard, remove_keyboard,
)
from models import DeliveryType, PaymentMethod
from repositories.firebase_repository import FirebaseRepository
from repositories.sheets_repository import SheetsRepository
from services import ClientService, InventoryService, OrderService
from utils.formatters import fmt_order_summary, fmt_product_card
from utils.validators import validate_address, validate_quantity, validate_telegram_file_id

logger = logging.getLogger(__name__)
router = Router(name="order")

# DI
_repo = FirebaseRepository()
_sheets = SheetsRepository()
_inventory = InventoryService(_repo)
_order_service = OrderService(_repo, _sheets, _inventory)
_client_service = ClientService(_repo, _sheets)


# ── CATÁLOGO ───────────────────────────────────────────────────────────────────

@router.message(F.text == "🛍️ Ver Catálogo")
async def show_catalog(message: Message, state: FSMContext) -> None:
    """Muestra el catálogo de productos disponibles."""
    await state.clear()

    if not _client_service.is_registered(message.from_user.id):
        await message.answer("⚠️ Primero necesitás registrarte. Enviá /start")
        return

    products = _inventory.get_available_products()
    if not products:
        await message.answer(
            "😔 En este momento no hay productos disponibles en stock.\n"
            "Volvé a revisar pronto, ¡estamos reponiendo mercadería!"
        )
        return

    await message.answer(
        "🛍️ <b>Catálogo de Sábanas</b>\n\n"
        "Seleccioná el producto que querés:",
        reply_markup=catalog_keyboard(products),
    )
    await state.set_state(OrderStates.selecting_product)


# ── SELECCIÓN DE PRODUCTO ─────────────────────────────────────────────────────

@router.callback_query(StateFilter(OrderStates.selecting_product), F.data.startswith("product:"))
async def select_product(callback: CallbackQuery, state: FSMContext) -> None:
    """Cliente elige un producto del catálogo."""
    product_id = callback.data.split(":")[1]
    product = _inventory.get_product(product_id)

    if not product or product.total_stock == 0:
        await callback.answer("⚠️ Este producto ya no tiene stock. Elegí otro.", show_alert=True)
        return

    await callback.answer()
    await state.update_data(product_id=product_id)

    await callback.message.answer(
        fmt_product_card(product) + "\n\n"
        "¿Cuántas unidades querés? <i>(máximo 50)</i>",
        reply_markup=cancel_keyboard(),
    )
    await state.set_state(OrderStates.entering_quantity)


# ── CANTIDAD ───────────────────────────────────────────────────────────────────

@router.message(StateFilter(OrderStates.entering_quantity), F.text)
async def enter_quantity(message: Message, state: FSMContext) -> None:
    """Valida y guarda la cantidad solicitada."""
    is_valid, qty, error = validate_quantity(message.text)
    if not is_valid:
        await message.answer(f"⚠️ {error}")
        return

    data = await state.get_data()
    product = _inventory.get_product(data["product_id"])

    if not product:
        await message.answer("❌ Producto no encontrado. Intentá de nuevo con /start")
        await state.clear()
        return

    # Verificar stock total (el stock exacto por bodega se verifica al confirmar)
    if qty > product.total_stock:
        await message.answer(
            f"⚠️ Solo tenemos <b>{product.total_stock}</b> unidades disponibles. "
            f"¿Cuántas querés? (máximo {product.total_stock})"
        )
        return

    await state.update_data(quantity=qty)
    await message.answer(
        f"✅ {qty} unidad(es) de <b>{product.name}</b> seleccionada(s).\n\n"
        "📦 ¿Cómo querés recibir tu pedido?",
        reply_markup=delivery_keyboard(),
    )
    await state.set_state(OrderStates.selecting_delivery)


# ── TIPO DE ENTREGA ───────────────────────────────────────────────────────────

@router.callback_query(StateFilter(OrderStates.selecting_delivery), F.data.startswith("delivery:"))
async def select_delivery(callback: CallbackQuery, state: FSMContext) -> None:
    """Cliente elige retiro en punto o envío por Servientrega."""
    delivery_type = callback.data.split(":")[1]
    await callback.answer()
    await state.update_data(delivery_type=delivery_type)

    if delivery_type == "servientrega":
        await callback.message.answer(
            "📍 Ingresá tu <b>dirección completa</b> de entrega:\n"
            "<i>(Calle, número, barrio, ciudad y referencia)</i>",
            reply_markup=cancel_keyboard(),
        )
        await state.set_state(OrderStates.entering_address)
    else:
        # Retiro en punto → ir directo a pago
        await state.update_data(delivery_address="Retiro en punto")
        await _show_payment_options(callback.message, state, is_pickup=True)


# ── DIRECCIÓN DE ENTREGA ──────────────────────────────────────────────────────

@router.message(StateFilter(OrderStates.entering_address), F.text)
async def enter_address(message: Message, state: FSMContext) -> None:
    """Valida y guarda la dirección de entrega."""
    is_valid, error = validate_address(message.text)
    if not is_valid:
        await message.answer(f"⚠️ {error}")
        return

    await state.update_data(delivery_address=message.text.strip())
    await _show_payment_options(message, state, is_pickup=False)


async def _show_payment_options(message: Message, state: FSMContext, is_pickup: bool) -> None:
    """Muestra las opciones de pago disponibles."""
    from config.settings import get_settings
    settings = get_settings()
    await message.answer(
        "💳 ¿Cómo querés pagar?\n\n"
        "⚠️ <b>El pago es anticipado.</b> Tu pedido se reserva en el momento que confirmamos el pago.\n"
        "Si hay algún problema, te devolvemos el dinero.",
        reply_markup=payment_keyboard(has_cash_option=is_pickup),
    )
    await state.set_state(OrderStates.selecting_payment)


# ── MÉTODO DE PAGO ────────────────────────────────────────────────────────────

@router.callback_query(StateFilter(OrderStates.selecting_payment), F.data.startswith("payment:"))
async def select_payment(callback: CallbackQuery, state: FSMContext) -> None:
    """Cliente elige método de pago."""
    payment_method = callback.data.split(":")[1]
    await callback.answer()
    await state.update_data(payment_method=payment_method)

    # Crear el pedido en Firestore
    order = await _create_order_from_state(callback.from_user.id, state)
    if not order:
        await callback.message.answer("❌ Error al crear el pedido. Intentá de nuevo con /start")
        await state.clear()
        return

    await state.update_data(current_order_id=order.id)

    # Mostrar resumen con instrucciones de pago
    from config.settings import get_settings
    settings = get_settings()
    summary = fmt_order_summary(order)

    payment_instructions = settings.payment_info_text if payment_method in ("usdt", "transferencia") else ""

    await callback.message.answer(
        f"{summary}\n\n{payment_instructions}\n\n"
        f"💵 <b>Monto a pagar: ${order.total:.2f}</b>\n\n"
        f"Una vez realizado el pago, <b>subí el comprobante</b> como imagen en este chat.",
        reply_markup=cancel_keyboard(),
    )
    await state.set_state(OrderStates.uploading_receipt)


# ── SUBIR COMPROBANTE ─────────────────────────────────────────────────────────

@router.message(StateFilter(OrderStates.uploading_receipt), F.photo)
async def upload_receipt(message: Message, state: FSMContext) -> None:
    """Cliente sube el comprobante de pago como foto."""
    from services.notification_service import NotificationService
    from aiogram import Bot

    data = await state.get_data()
    order_id = data.get("current_order_id")
    if not order_id:
        await message.answer("❌ Pedido no encontrado. Reiniciá con /start")
        await state.clear()
        return

    # Usar la foto de mayor resolución (última en la lista)
    file_id = message.photo[-1].file_id
    if not validate_telegram_file_id(file_id):
        await message.answer("⚠️ No se pudo procesar la imagen. Intentá nuevamente.")
        return

    # Registrar comprobante
    order = _order_service.record_receipt_upload(order_id, file_id)
    if not order:
        await message.answer("❌ Error registrando el comprobante. Contactá soporte.")
        await state.clear()
        return

    await state.clear()

    await message.answer(
        "✅ <b>¡Comprobante recibido!</b>\n\n"
        f"📋 Tu pedido <code>{order_id}</code> está siendo revisado.\n"
        "Te notificaremos en menos de 4 horas cuando esté confirmado.\n\n"
        "¡Gracias por tu compra! 🛏️",
        reply_markup=remove_keyboard(),
    )

    # Notificar a admins (necesita el bot instance)
    bot: Bot = message.bot
    notification_service = NotificationService(bot)
    await notification_service.notify_admins_new_receipt(order)


# ── CANCELAR FLUJO ─────────────────────────────────────────────────────────────

@router.callback_query(F.data == "cancel")
async def cancel_flow(callback: CallbackQuery, state: FSMContext) -> None:
    """Cancela el flujo actual y regresa al menú principal."""
    from keyboards import main_menu_keyboard
    await state.clear()
    await callback.answer()
    await callback.message.answer(
        "❌ Operación cancelada. ¿Qué querés hacer?",
        reply_markup=main_menu_keyboard(),
    )


# ── HELPER: Crear pedido desde estado FSM ─────────────────────────────────────

async def _create_order_from_state(telegram_id: int, state: FSMContext):
    """Construye y guarda un Order a partir del estado FSM acumulado."""
    from config.settings import get_settings
    settings = get_settings()
    data = await state.get_data()

    client = _client_service.get(telegram_id)
    if not client:
        return None

    product = _inventory.get_product(data["product_id"])
    if not product:
        return None

    delivery_type = DeliveryType(data["delivery_type"])
    payment_method = PaymentMethod(data["payment_method"])

    # Determinar bodega: la más cercana al cliente o la que tenga stock
    bodega = client.nearest_bodega or "Casa 1"
    if not _inventory.has_stock(product.id, bodega, data["quantity"]):
        # Buscar otra bodega con stock
        for b in ["Casa 1", "Casa 2", "Casa 3"]:
            if _inventory.has_stock(product.id, b, data["quantity"]):
                bodega = b
                break

    return _order_service.create_order(
        client=client,
        product=product,
        quantity=data["quantity"],
        delivery_type=delivery_type,
        delivery_address=data.get("delivery_address", ""),
        payment_method=payment_method,
        bodega=bodega,
        vendedora_name=data.get("vendedora_name", ""),
    )
