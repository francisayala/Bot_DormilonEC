"""
Formateadores de mensajes para el bot.
Centraliza la generación de textos para consistencia visual y facilitar tests.
"""
from __future__ import annotations

from models import Order, Product, Client, OrderStatus


def fmt_money(amount: float) -> str:
    """Formatea un monto como $XX.XX."""
    return f"${amount:.2f}"


def fmt_order_summary(order: Order) -> str:
    """Genera el resumen de un pedido para mostrar al cliente."""
    delivery_text = (
        "🏠 Retiro en punto (gratis)"
        if order.delivery_type.value == "retiro"
        else f"🚚 Servientrega → {order.delivery_address}"
    )
    payment_label = {
        "transferencia": "🏦 Transferencia bancaria",
        "usdt": "💎 USDT",
        "efectivo": "💵 Efectivo",
    }.get(order.payment_method.value, order.payment_method.value)

    return (
        f"📋 <b>Resumen de tu pedido</b>\n\n"
        f"🛏 <b>Producto:</b> {order.item.product_name}\n"
        f"📦 <b>Cantidad:</b> {order.item.quantity}\n"
        f"💰 <b>Precio unitario:</b> {fmt_money(order.item.unit_price)}\n"
        f"💵 <b>Subtotal:</b> {fmt_money(order.item.subtotal)}\n"
        f"🚚 <b>Envío:</b> {fmt_money(order.shipping_cost)}\n"
        f"━━━━━━━━━━━━━━━━━\n"
        f"🧾 <b>TOTAL: {fmt_money(order.total)}</b>\n\n"
        f"📍 <b>Entrega:</b> {delivery_text}\n"
        f"💳 <b>Pago:</b> {payment_label}\n"
        f"🏚 <b>Bodega asignada:</b> {order.bodega}\n"
    )


def fmt_product_card(product: Product) -> str:
    """Genera la tarjeta de un producto para el catálogo."""
    stock_emoji = "✅" if product.total_stock > 5 else ("⚠️" if product.total_stock > 0 else "❌")
    return (
        f"🛏 <b>{product.name}</b>\n"
        f"💰 Precio: <b>{fmt_money(product.price)}</b>\n"
        f"{stock_emoji} Stock disponible: {product.total_stock} unidades\n"
        f"📝 {product.description}"
    )


def fmt_admin_order_alert(order: Order) -> str:
    """Alerta para administradores cuando se sube un comprobante."""
    return (
        f"🔔 <b>NUEVO COMPROBANTE DE PAGO</b>\n\n"
        f"🆔 Pedido: <code>{order.id}</code>\n"
        f"👤 Cliente: {order.client_name}\n"
        f"📱 Teléfono: {order.client_phone}\n"
        f"🛏 Producto: {order.item.product_name} × {order.item.quantity}\n"
        f"💵 Total: <b>{fmt_money(order.total)}</b>\n"
        f"💳 Método: {order.payment_method.value.upper()}\n"
        f"📍 Entrega: {order.delivery_type.value}\n"
        f"🏚 Bodega: {order.bodega}\n\n"
        f"⬆️ El comprobante está en el mensaje anterior."
    )


def fmt_bodega_dispatch_alert(order: Order) -> str:
    """Notificación a la bodega para preparar el despacho."""
    entrega = (
        "📥 RETIRO EN PUNTO"
        if order.delivery_type.value == "retiro"
        else f"🚚 ENVÍO SERVIENTREGA\n   📍 {order.delivery_address}"
    )
    return (
        f"📦 <b>NUEVO PEDIDO PARA DESPACHAR</b>\n\n"
        f"🆔 <code>{order.id}</code>\n"
        f"🛏 {order.item.product_name} × {order.item.quantity}\n"
        f"👤 {order.client_name} — {order.client_phone}\n"
        f"💵 Total cobrado: <b>{fmt_money(order.total)}</b>\n"
        f"📮 Tipo de entrega: {entrega}\n\n"
        f"✅ Pago VERIFICADO. Proceder con el empaque."
    )


def fmt_order_status_update(order: Order) -> str:
    """Notificación al cliente sobre cambio de estado."""
    status_messages = {
        OrderStatus.PAGO_VERIFICADO: "✅ Tu pago fue verificado. Estamos preparando tu pedido.",
        OrderStatus.EN_PREPARACION: "📦 Tu pedido está siendo empacado.",
        OrderStatus.ENVIADO: f"🚚 Tu pedido fue enviado.\n📋 Número de guía: <code>{order.tracking_number}</code>",
        OrderStatus.ENTREGADO: "🎉 ¡Tu pedido fue entregado! Gracias por tu compra.",
        OrderStatus.CANCELADO: "❌ Tu pedido fue cancelado. Contactá soporte si tenés preguntas.",
    }
    msg = status_messages.get(order.status, f"Estado actualizado: {order.status.value}")
    return f"📋 <b>Actualización de tu pedido</b>\n\n{msg}"
