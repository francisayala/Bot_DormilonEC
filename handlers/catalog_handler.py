"""
CatalogHandler — Maneja secciones informativas del bot (sobre nosotros, soporte).
"""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message
from config.settings import get_settings

router = Router(name="catalog")


@router.message(F.text == "ℹ️ Sobre Nosotros")
async def about_us(message: Message) -> None:
    await message.answer(
        "🛏️ <b>LineHome EC</b>\n\n"
        "Somos una tienda de sábanas de calidad con distribución en 3 puntos "
        "estratégicos de Ecuador.\n\n"
        "✅ Sábanas de calidad media-alta\n"
        "✅ Pago seguro: transferencia bancaria y USDT\n"
        "✅ Envíos por Servientrega a todo el país\n"
        "✅ Retiro sin costo en nuestros puntos\n\n"
        "💬 ¿Dudas? Usá la opción <b>Soporte</b>."
    )


@router.message(F.text == "📞 Soporte")
async def support(message: Message) -> None:
    await message.answer(
        "📞 <b>Soporte LineHome EC</b>\n\n"
        "Nuestro equipo responde en menos de 4 horas en horario laboral.\n\n"
        "📌 Describí tu consulta o problema y te ayudamos a resolverlo.\n\n"
        "<i>Si tu pedido tiene un problema, indicá el ID del pedido "
        "(formato: LH-YYYYMMDD-XXXXXX)</i>"
    )
