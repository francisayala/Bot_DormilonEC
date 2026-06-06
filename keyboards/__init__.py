"""
Keyboards para el bot de Telegram.
Todos los botones son generados dinámicamente según el estado del negocio.
"""
from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton, InlineKeyboardMarkup,
    KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from models import Order, Product


# ── MENÚ PRINCIPAL ─────────────────────────────────────────────────────────────

def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🛍️ Ver Catálogo"), KeyboardButton(text="📦 Mis Pedidos")],
            [KeyboardButton(text="ℹ️ Sobre Nosotros"), KeyboardButton(text="📞 Soporte")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Seleccioná una opción",
    )


def remove_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


# ── CATÁLOGO ───────────────────────────────────────────────────────────────────

def catalog_keyboard(products: list[Product]) -> InlineKeyboardMarkup:
    """Genera los botones del catálogo con stock visible."""
    builder = InlineKeyboardBuilder()
    for product in products:
        stock_label = f"({product.total_stock} uds.)" if product.total_stock > 0 else "(sin stock)"
        builder.button(
            text=f"🛏 {product.name} — ${product.price:.2f} {stock_label}",
            callback_data=f"product:{product.id}",
        )
    builder.adjust(1)  # Una columna
    return builder.as_markup()


# ── PEDIDO ─────────────────────────────────────────────────────────────────────

def delivery_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Retiro en punto (GRATIS)", callback_data="delivery:retiro")],
        [InlineKeyboardButton(text="🚚 Envío Servientrega (+$4.00)", callback_data="delivery:servientrega")],
    ])


def payment_keyboard(has_cash_option: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="🏦 Transferencia Bancaria", callback_data="payment:transferencia")],
        [InlineKeyboardButton(text="💎 USDT (TRC20 / BEP20 / Binance Pay)", callback_data="payment:usdt")],
    ]
    if has_cash_option:
        rows.append([InlineKeyboardButton(text="💵 Efectivo (solo retiro en punto)", callback_data="payment:efectivo")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_order_keyboard(order_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Confirmar pedido", callback_data=f"confirm_order:{order_id}"),
            InlineKeyboardButton(text="❌ Cancelar", callback_data="cancel_order"),
        ],
    ])


def confirm_delivery_keyboard(order_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Confirmo que lo recibí", callback_data=f"delivered:{order_id}")],
    ])


# ── ADMINISTRADOR ─────────────────────────────────────────────────────────────

def admin_verify_payment_keyboard(order_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Verificar y aprobar", callback_data=f"admin_approve:{order_id}"),
            InlineKeyboardButton(text="❌ Rechazar", callback_data=f"admin_reject:{order_id}"),
        ],
    ])


def admin_pending_orders_keyboard(orders: list[Order]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for order in orders:
        builder.button(
            text=f"📋 {order.id} — {order.client_name} — ${order.total:.2f}",
            callback_data=f"admin_review:{order.id}",
        )
    builder.adjust(1)
    return builder.as_markup()


# ── CANCELAR (estado general) ─────────────────────────────────────────────────

def cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Cancelar", callback_data="cancel")],
    ])
