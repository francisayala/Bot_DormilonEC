"""
Capa de Servicios — Lógica de negocio del bot LineHome EC.
Cada servicio tiene una responsabilidad única (SRP).
Los servicios no conocen aiogram ni Telegram directamente.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime

from config.settings import COMMISSION_TIER_1, COMMISSION_TIER_2, COMMISSION_TIER_3
from config.settings import COMMISSION_TIER_1_MAX, COMMISSION_TIER_2_MAX
from config.settings import get_settings
from models import (
    Client, DeliveryType, Order, OrderItem, OrderStatus,
    PaymentMethod, Product,
)
from repositories.firebase_repository import FirebaseRepository
from repositories.sheets_repository import SheetsRepository
from utils.geo import find_nearest_bodega

logger = logging.getLogger(__name__)


# ── ClientService ──────────────────────────────────────────────────────────────

class ClientService:
    """Gestión del ciclo de vida de clientes."""

    def __init__(self, repo: FirebaseRepository, sheets: SheetsRepository) -> None:
        self._repo = repo
        self._sheets = sheets

    def is_registered(self, telegram_id: int) -> bool:
        return self._repo.client_exists(telegram_id)

    def register(
        self,
        telegram_id: int,
        name: str,
        phone: str,
        latitude: float | None = None,
        longitude: float | None = None,
    ) -> Client:
        """Registra un nuevo cliente y calcula su bodega más cercana."""
        settings = get_settings()
        nearest_bodega = None

        if latitude is not None and longitude is not None:
            nearest_bodega, _ = find_nearest_bodega(
                latitude, longitude, settings.bodega_coordinates
            )

        client = Client(
            telegram_id=telegram_id,
            name=name,
            phone=phone,
            latitude=latitude,
            longitude=longitude,
            nearest_bodega=nearest_bodega,
        )
        self._repo.save_client(client)
        self._sheets.backup_client(telegram_id, name, phone, nearest_bodega or "—")
        logger.info("Cliente registrado — bodega asignada: %s", nearest_bodega)
        return client

    def get(self, telegram_id: int) -> Client | None:
        return self._repo.get_client(telegram_id)


# ── InventoryService ───────────────────────────────────────────────────────────

class InventoryService:
    """Consulta y actualización de stock."""

    def __init__(self, repo: FirebaseRepository) -> None:
        self._repo = repo

    def get_available_products(self) -> list[Product]:
        """Retorna productos con stock > 0 en al menos una bodega."""
        return [p for p in self._repo.get_all_products() if p.total_stock > 0]

    def has_stock(self, product_id: str, bodega: str, quantity: int) -> bool:
        """Verifica si una bodega tiene suficiente stock para un pedido."""
        product = self._repo.get_product(product_id)
        if not product:
            return False
        return product.stock_for_bodega(bodega) >= quantity

    def reserve_stock(self, product_id: str, bodega: str, quantity: int) -> bool:
        """Descuenta stock al confirmar una venta. Retorna False si no hay stock."""
        if not self.has_stock(product_id, bodega, quantity):
            return False
        self._repo.update_stock(product_id, bodega, -quantity)
        return True

    def get_product(self, product_id: str) -> Product | None:
        return self._repo.get_product(product_id)


# ── OrderService ───────────────────────────────────────────────────────────────

class OrderService:
    """Creación y gestión del ciclo de vida de pedidos."""

    def __init__(
        self,
        repo: FirebaseRepository,
        sheets: SheetsRepository,
        inventory: InventoryService,
    ) -> None:
        self._repo = repo
        self._sheets = sheets
        self._inventory = inventory

    def create_order(
        self,
        client: Client,
        product: Product,
        quantity: int,
        delivery_type: DeliveryType,
        delivery_address: str,
        payment_method: PaymentMethod,
        bodega: str,
        vendedora_name: str = "",
    ) -> Order:
        """
        Crea un pedido nuevo.
        El pago y despacho ocurren en pasos posteriores.
        """
        settings = get_settings()
        shipping = settings.COSTO_SERVIENTREGA if delivery_type == DeliveryType.SERVIENTREGA else 0.0
        commission = settings.COMMISSION_RATE if vendedora_name else 0.0

        order_id = f"LH-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

        order = Order(
            id=order_id,
            client_telegram_id=client.telegram_id,
            client_name=client.name,
            client_phone=client.phone,
            item=OrderItem(
                product_id=product.id,
                product_name=product.name,
                quantity=quantity,
                unit_price=product.price,
                unit_cost=product.cost,
            ),
            delivery_type=delivery_type,
            delivery_address=delivery_address,
            payment_method=payment_method,
            bodega=bodega,
            shipping_cost=shipping,
            commission=commission,
            vendedora_name=vendedora_name,
        )
        self._repo.save_order(order)
        logger.info("Pedido creado: %s", order_id)
        return order

    def record_receipt_upload(self, order_id: str, receipt_file_id: str) -> Order | None:
        """Registra que el cliente subió el comprobante de pago."""
        order = self._repo.get_order(order_id)
        if not order:
            return None
        self._repo.update_order_status(
            order_id,
            OrderStatus.PAGO_SUBIDO,
            extra_fields={"receipt_file_id": receipt_file_id},
        )
        # Retornar orden actualizada
        order.receipt_file_id = receipt_file_id
        order.status = OrderStatus.PAGO_SUBIDO
        return order

    def confirm_payment(self, order_id: str, admin_id: int) -> Order | None:
        """Admin verifica el pago y activa el despacho."""
        order = self._repo.get_order(order_id)
        if not order:
            return None
        # Descontar stock
        self._inventory.reserve_stock(order.item.product_id, order.bodega, order.item.quantity)
        self._repo.update_order_status(
            order_id,
            OrderStatus.PAGO_VERIFICADO,
            extra_fields={"verified_by_admin": admin_id},
        )
        order.status = OrderStatus.PAGO_VERIFICADO
        # Backup en Sheets
        self._sheets.backup_order(order)
        return order

    def reject_payment(self, order_id: str, admin_id: int) -> Order | None:
        """Admin rechaza el comprobante."""
        self._repo.update_order_status(
            order_id,
            OrderStatus.CANCELADO,
            extra_fields={"rejected_by_admin": admin_id},
        )
        return self._repo.get_order(order_id)

    def mark_dispatched(self, order_id: str, tracking_number: str = "") -> Order | None:
        """Bodega marca el pedido como enviado."""
        self._repo.update_order_status(
            order_id,
            OrderStatus.ENVIADO,
            extra_fields={"tracking_number": tracking_number},
        )
        return self._repo.get_order(order_id)

    def mark_delivered(self, order_id: str) -> None:
        """Cliente confirma recepción."""
        self._repo.update_order_status(order_id, OrderStatus.ENTREGADO)

    def get_pending_verification(self) -> list[Order]:
        return self._repo.get_pending_payment_orders()

    def get_order(self, order_id: str) -> Order | None:
        return self._repo.get_order(order_id)


# ── CommissionService ──────────────────────────────────────────────────────────

class CommissionService:
    """Cálculo de comisiones según escala motivacional."""

    @staticmethod
    def calculate(monthly_sales: int) -> float:
        """
        Retorna la comisión por venta según ventas del mes.
        Escala: 1-5 → $3.50 | 6-10 → $4.00 | 11+ → $4.50
        """
        if monthly_sales <= COMMISSION_TIER_1_MAX:
            return COMMISSION_TIER_1
        elif monthly_sales <= COMMISSION_TIER_2_MAX:
            return COMMISSION_TIER_2
        else:
            return COMMISSION_TIER_3

    @staticmethod
    def calculate_profit_split(net_profit: float, current_lot: int) -> dict[str, float]:
        """
        Calcula la distribución de utilidades según el lote actual.
        Lotes 1-3: 100% reinversión | 4-6: 50/50 | 7+: 30/70
        """
        if current_lot <= 3:
            reinvestment_pct = 1.0
        elif current_lot <= 6:
            reinvestment_pct = 0.5
        else:
            reinvestment_pct = 0.3

        reinvestment = net_profit * reinvestment_pct
        to_distribute = net_profit * (1 - reinvestment_pct)
        per_partner = to_distribute / 3

        return {
            "reinvestment": round(reinvestment, 2),
            "per_partner": round(per_partner, 2),
            "total_partners": round(to_distribute, 2),
        }
