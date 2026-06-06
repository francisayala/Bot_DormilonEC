"""
Modelos de datos inmutables (dataclasses).
Sin lógica de negocio — solo estructura y validación básica de tipos.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


# ── Enumeraciones ──────────────────────────────────────────────────────────────

class DeliveryType(str, Enum):
    RETIRO = "retiro"
    SERVIENTREGA = "servientrega"


class PaymentMethod(str, Enum):
    TRANSFERENCIA = "transferencia"
    USDT = "usdt"
    EFECTIVO = "efectivo"


class OrderStatus(str, Enum):
    PENDIENTE_PAGO = "pendiente_pago"
    PAGO_SUBIDO = "pago_subido"
    PAGO_VERIFICADO = "pago_verificado"
    EN_PREPARACION = "en_preparacion"
    ENVIADO = "enviado"
    ENTREGADO = "entregado"
    CANCELADO = "cancelado"


class PaymentStatus(str, Enum):
    PENDIENTE = "pendiente"
    VERIFICADO = "verificado"
    RECHAZADO = "rechazado"


# ── Modelos ────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Client:
    """Representa un cliente registrado en el sistema."""
    telegram_id: int
    name: str
    phone: str
    latitude: float | None = None
    longitude: float | None = None
    nearest_bodega: str | None = None
    registered_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "telegram_id": self.telegram_id,
            "name": self.name,
            "phone": self.phone,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "nearest_bodega": self.nearest_bodega,
            "registered_at": self.registered_at.isoformat(),
        }


@dataclass(frozen=True)
class Product:
    """Representa un producto del catálogo."""
    id: str
    name: str
    price: float
    cost: float
    stock_casa1: int
    stock_casa2: int
    stock_casa3: int
    description: str = ""
    photo_url: str = ""

    @property
    def total_stock(self) -> int:
        return self.stock_casa1 + self.stock_casa2 + self.stock_casa3

    @property
    def margin(self) -> float:
        return self.price - self.cost

    def stock_for_bodega(self, bodega: str) -> int:
        mapping = {
            "Casa 1": self.stock_casa1,
            "Casa 2": self.stock_casa2,
            "Casa 3": self.stock_casa3,
        }
        return mapping.get(bodega, 0)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "price": self.price,
            "cost": self.cost,
            "stock_casa1": self.stock_casa1,
            "stock_casa2": self.stock_casa2,
            "stock_casa3": self.stock_casa3,
            "description": self.description,
            "photo_url": self.photo_url,
        }


@dataclass(frozen=True)
class OrderItem:
    """Un ítem dentro de un pedido."""
    product_id: str
    product_name: str
    quantity: int
    unit_price: float
    unit_cost: float

    @property
    def subtotal(self) -> float:
        return self.unit_price * self.quantity

    @property
    def gross_margin(self) -> float:
        return (self.unit_price - self.unit_cost) * self.quantity


@dataclass
class Order:
    """Representa un pedido completo."""
    id: str
    client_telegram_id: int
    client_name: str
    client_phone: str
    item: OrderItem
    delivery_type: DeliveryType
    delivery_address: str
    payment_method: PaymentMethod
    bodega: str
    status: OrderStatus = OrderStatus.PENDIENTE_PAGO
    shipping_cost: float = 0.0
    commission: float = 0.0
    vendedora_name: str = ""
    tracking_number: str = ""
    receipt_file_id: str = ""    # file_id de Telegram del comprobante
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    notes: str = ""

    @property
    def total(self) -> float:
        return self.item.subtotal + self.shipping_cost

    @property
    def net_profit(self) -> float:
        return self.item.gross_margin - self.commission

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "client_telegram_id": self.client_telegram_id,
            "client_name": self.client_name,
            "client_phone": self.client_phone,
            "product_id": self.item.product_id,
            "product_name": self.item.product_name,
            "quantity": self.item.quantity,
            "unit_price": self.item.unit_price,
            "unit_cost": self.item.unit_cost,
            "subtotal": self.item.subtotal,
            "delivery_type": self.delivery_type.value,
            "delivery_address": self.delivery_address,
            "payment_method": self.payment_method.value,
            "bodega": self.bodega,
            "status": self.status.value,
            "shipping_cost": self.shipping_cost,
            "commission": self.commission,
            "vendedora_name": self.vendedora_name,
            "tracking_number": self.tracking_number,
            "receipt_file_id": self.receipt_file_id,
            "total": self.total,
            "net_profit": self.net_profit,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "notes": self.notes,
        }


@dataclass(frozen=True)
class Payment:
    """Registro de un pago asociado a un pedido."""
    order_id: str
    method: PaymentMethod
    amount: float
    currency: str              # "USD" o "USDT"
    receipt_file_id: str       # file_id en Telegram
    status: PaymentStatus = PaymentStatus.PENDIENTE
    verified_by: int | None = None   # telegram_id del admin que verificó
    verified_at: datetime | None = None
    transaction_hash: str = ""  # Para USDT

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "method": self.method.value,
            "amount": self.amount,
            "currency": self.currency,
            "receipt_file_id": self.receipt_file_id,
            "status": self.status.value,
            "verified_by": self.verified_by,
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
            "transaction_hash": self.transaction_hash,
        }
