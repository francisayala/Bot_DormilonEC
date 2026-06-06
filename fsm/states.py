"""
Estados FSM (Finite State Machine) para todos los flujos de conversación.
Cada grupo de estados corresponde a un flujo específico del bot.
"""
from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    """Flujo de registro de nuevo cliente."""
    waiting_for_name = State()
    waiting_for_phone = State()
    waiting_for_location = State()
    confirming_data = State()


class OrderStates(StatesGroup):
    """Flujo completo de un pedido."""
    selecting_product = State()
    entering_quantity = State()
    selecting_delivery = State()
    entering_address = State()      # Solo si elige Servientrega
    selecting_payment = State()
    uploading_receipt = State()
    waiting_confirmation = State()  # Esperando verificación del vendedor


class AdminStates(StatesGroup):
    """Flujo de administración para verificar pagos y gestionar pedidos."""
    verifying_payment = State()
    entering_tracking_number = State()  # N° guía Servientrega
    confirming_dispatch = State()


class SupportStates(StatesGroup):
    """Flujo para soporte al cliente."""
    describing_issue = State()
