"""
Dormilon EC Bot — Punto de entrada principal.

Responsabilidad única: inicializar componentes, registrar routers
y lanzar el polling. Sin lógica de negocio aquí.
"""
import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config.firebase_setup import initialize_firebase
from config.settings import get_settings
from handlers import (
    admin_handler,
    catalog_handler,
    order_handler,
    payment_handler,
    start_handler,
)
from middleware.logging_middleware import LoggingMiddleware
from middleware.throttling_middleware import ThrottlingMiddleware

# ── Logging seguro: sin datos sensibles en los mensajes ────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def _build_dispatcher() -> Dispatcher:
    """
    Construye el Dispatcher con storage, middleware y routers.
    Separado de main() para facilitar tests unitarios.
    """
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # Middleware (orden importa: throttling primero, logging después)
    dp.message.middleware(ThrottlingMiddleware(rate_limit=1.0))
    dp.callback_query.middleware(ThrottlingMiddleware(rate_limit=0.5))
    dp.message.middleware(LoggingMiddleware())
    dp.callback_query.middleware(LoggingMiddleware())

    # Routers en orden de prioridad
    dp.include_router(start_handler.router)
    dp.include_router(catalog_handler.router)
    dp.include_router(order_handler.router)
    dp.include_router(payment_handler.router)
    dp.include_router(admin_handler.router)

    return dp


async def main() -> None:
    """Inicializa Firebase, bot y arranca el polling."""
    settings = get_settings()

    # Inicializar Firebase (falla rápido si las credenciales son incorrectas)
    try:
        initialize_firebase()
        logger.info("Firebase inicializado correctamente")
    except Exception as exc:
        logger.critical("No se pudo inicializar Firebase: %s", exc)
        sys.exit(1)

    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = _build_dispatcher()

    logger.info("Bot iniciando — descartando updates pendientes")
    await bot.delete_webhook(drop_pending_updates=True)

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("Bot detenido limpiamente")


if __name__ == "__main__":
    asyncio.run(main())
