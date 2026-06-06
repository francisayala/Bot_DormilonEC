"""
StartHandler — Maneja /start y el flujo completo de registro de clientes.
FSM: RegistrationStates (name → phone → location → confirm).
"""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    KeyboardButton, Message, ReplyKeyboardMarkup, ReplyKeyboardRemove,
)

from fsm.states import RegistrationStates
from keyboards import main_menu_keyboard, remove_keyboard
from repositories.firebase_repository import FirebaseRepository
from repositories.sheets_repository import SheetsRepository
from services import ClientService
from utils.validators import validate_name, validate_phone, validate_location

logger = logging.getLogger(__name__)
router = Router(name="start")

# Inyección de dependencias (se instancian una vez por módulo)
_repo = FirebaseRepository()
_sheets = SheetsRepository()
_client_service = ClientService(_repo, _sheets)


# ── /start ─────────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    """Punto de entrada principal del bot."""
    await state.clear()  # Limpia cualquier estado anterior

    if _client_service.is_registered(message.from_user.id):
        client = _client_service.get(message.from_user.id)
        await message.answer(
            f"👋 ¡Bienvenido de vuelta, <b>{client.name}</b>!\n\n"
            f"¿Qué querés hacer hoy?",
            reply_markup=main_menu_keyboard(),
        )
    else:
        await message.answer(
            "👋 ¡Hola! Bienvenido a <b>LineHome EC</b> 🛏️\n\n"
            "Somos tu tienda de sábanas de calidad en Ecuador.\n"
            "Para comenzar, necesito registrarte.\n\n"
            "📝 ¿Cuál es tu <b>nombre completo</b>?",
            reply_markup=remove_keyboard(),
        )
        await state.set_state(RegistrationStates.waiting_for_name)


# ── REGISTRO: Nombre ───────────────────────────────────────────────────────────

@router.message(StateFilter(RegistrationStates.waiting_for_name), F.text)
async def process_name(message: Message, state: FSMContext) -> None:
    """Recibe y valida el nombre del cliente."""
    is_valid, error = validate_name(message.text)
    if not is_valid:
        await message.answer(f"⚠️ {error}\n\nPor favor, ingresá tu nombre completo.")
        return

    await state.update_data(name=message.text.strip())
    await message.answer(
        f"✅ Perfecto, <b>{message.text.strip()}</b>.\n\n"
        "📱 Ahora ingresá tu <b>número de teléfono</b> de contacto:\n"
        "<i>(Ej: 0987654321 o +593987654321)</i>",
    )
    await state.set_state(RegistrationStates.waiting_for_phone)


# ── REGISTRO: Teléfono ────────────────────────────────────────────────────────

@router.message(StateFilter(RegistrationStates.waiting_for_phone), F.text)
async def process_phone(message: Message, state: FSMContext) -> None:
    """Recibe y valida el teléfono."""
    is_valid, error = validate_phone(message.text)
    if not is_valid:
        await message.answer(f"⚠️ {error}\n\nIngresá tu número de teléfono.")
        return

    await state.update_data(phone=message.text.strip())

    # Pedir ubicación con botón nativo de Telegram
    location_kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📍 Compartir mi ubicación", request_location=True)],
            [KeyboardButton(text="⏭️ Omitir ubicación")],
        ],
        resize_keyboard=True,
    )
    await message.answer(
        "📍 ¿Podés compartir tu <b>ubicación</b>?\n\n"
        "Esto nos ayuda a asignarte la bodega más cercana y agilizar la entrega.\n"
        "<i>(Podés omitirlo si preferís)</i>",
        reply_markup=location_kb,
    )
    await state.set_state(RegistrationStates.waiting_for_location)


# ── REGISTRO: Ubicación (GPS) ─────────────────────────────────────────────────

@router.message(StateFilter(RegistrationStates.waiting_for_location), F.location)
async def process_location(message: Message, state: FSMContext) -> None:
    """Recibe la ubicación GPS del cliente."""
    lat = message.location.latitude
    lng = message.location.longitude

    is_valid, error = validate_location(lat, lng)
    if not is_valid:
        await message.answer(f"⚠️ {error}")
        return

    await state.update_data(latitude=lat, longitude=lng)
    await _finalize_registration(message, state)


# ── REGISTRO: Omitir ubicación ────────────────────────────────────────────────

@router.message(StateFilter(RegistrationStates.waiting_for_location), F.text == "⏭️ Omitir ubicación")
async def skip_location(message: Message, state: FSMContext) -> None:
    """El cliente decide no compartir ubicación."""
    await state.update_data(latitude=None, longitude=None)
    await _finalize_registration(message, state)


# ── REGISTRO: Finalizar ───────────────────────────────────────────────────────

async def _finalize_registration(message: Message, state: FSMContext) -> None:
    """Guarda el cliente y muestra el menú principal."""
    data = await state.get_data()
    client = _client_service.register(
        telegram_id=message.from_user.id,
        name=data["name"],
        phone=data["phone"],
        latitude=data.get("latitude"),
        longitude=data.get("longitude"),
    )
    await state.clear()

    bodega_text = f"\n🏚 Bodega más cercana: <b>{client.nearest_bodega}</b>" if client.nearest_bodega else ""

    await message.answer(
        f"🎉 <b>¡Registro completado!</b>\n\n"
        f"👤 Nombre: {client.name}\n"
        f"📱 Teléfono: {client.phone}"
        f"{bodega_text}\n\n"
        f"Ya podés explorar nuestro catálogo y hacer tu primer pedido.",
        reply_markup=main_menu_keyboard(),
    )


# ── MENSAJES NO ESPERADOS en estados de registro ──────────────────────────────

@router.message(
    StateFilter(
        RegistrationStates.waiting_for_name,
        RegistrationStates.waiting_for_phone,
        RegistrationStates.waiting_for_location,
    )
)
async def handle_unexpected_input(message: Message, state: FSMContext) -> None:
    """Responde a inputs no esperados durante el registro."""
    current_state = await state.get_state()
    hints = {
        RegistrationStates.waiting_for_name: "Por favor, escribí tu nombre completo.",
        RegistrationStates.waiting_for_phone: "Por favor, ingresá tu número de teléfono.",
        RegistrationStates.waiting_for_location: "Usá el botón para compartir tu ubicación o tocá 'Omitir'.",
    }
    hint = hints.get(current_state, "Seguí las instrucciones del paso actual.")
    await message.answer(f"⚠️ {hint}")
