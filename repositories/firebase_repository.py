"""
FirebaseRepository — Capa de acceso a datos con Firestore.
Principio: toda interacción con la base de datos pasa por aquí.
Usa consultas parametrizadas (Firestore SDK); nunca concatenación de strings.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from google.cloud.firestore_v1 import DocumentSnapshot
from google.cloud.firestore_v1.base_query import FieldFilter

from config.firebase_setup import get_firestore_client
from models import Client, Order, OrderStatus, Product

logger = logging.getLogger(__name__)

# ── Nombres de colecciones (constantes para evitar typos) ──────────────────────
CLIENTS_COL = "clients"
ORDERS_COL = "orders"
PRODUCTS_COL = "products"
PAYMENTS_COL = "payments"


class FirebaseRepository:
    """
    Repositorio de Firestore.
    Todos los métodos son async-safe (Firestore SDK sincrónico pero rápido).
    """

    def __init__(self) -> None:
        self._db = get_firestore_client()

    # ── CLIENTS ───────────────────────────────────────────────────────────────

    def save_client(self, client: Client) -> None:
        """Guarda o actualiza un cliente. Usa el telegram_id como doc ID."""
        doc_id = str(client.telegram_id)
        self._db.collection(CLIENTS_COL).document(doc_id).set(client.to_dict())
        logger.info("Cliente guardado — id: [REDACTED]")  # No logueamos el ID real

    def get_client(self, telegram_id: int) -> Client | None:
        """Recupera un cliente por su telegram_id."""
        doc = self._db.collection(CLIENTS_COL).document(str(telegram_id)).get()
        if not doc.exists:
            return None
        return self._client_from_doc(doc)

    def client_exists(self, telegram_id: int) -> bool:
        """Retorna True si el cliente ya está registrado."""
        doc = self._db.collection(CLIENTS_COL).document(str(telegram_id)).get()
        return doc.exists

    # ── ORDERS ────────────────────────────────────────────────────────────────

    def save_order(self, order: Order) -> None:
        """Guarda un pedido nuevo o actualiza uno existente."""
        self._db.collection(ORDERS_COL).document(order.id).set(order.to_dict())
        logger.info("Pedido guardado — id: %s", order.id)

    def update_order_status(
        self,
        order_id: str,
        new_status: OrderStatus,
        extra_fields: dict[str, Any] | None = None,
    ) -> None:
        """Actualiza el estado de un pedido y campos adicionales opcionales."""
        fields: dict[str, Any] = {
            "status": new_status.value,
            "updated_at": datetime.utcnow().isoformat(),
        }
        if extra_fields:
            fields.update(extra_fields)
        self._db.collection(ORDERS_COL).document(order_id).update(fields)
        logger.info("Pedido %s → estado: %s", order_id, new_status.value)

    def get_order(self, order_id: str) -> Order | None:
        """Recupera un pedido por su ID."""
        doc = self._db.collection(ORDERS_COL).document(order_id).get()
        if not doc.exists:
            return None
        return self._order_from_dict(doc.to_dict())

    def get_pending_payment_orders(self) -> list[Order]:
        """Retorna pedidos con comprobante subido y pendientes de verificación."""
        query = (
            self._db.collection(ORDERS_COL)
            .where(filter=FieldFilter("status", "==", OrderStatus.PAGO_SUBIDO.value))
            .limit(50)
        )
        return [self._order_from_dict(doc.to_dict()) for doc in query.stream()]

    # ── PRODUCTS ──────────────────────────────────────────────────────────────

    def get_all_products(self) -> list[Product]:
        """Retorna todos los productos activos del catálogo."""
        query = (
            self._db.collection(PRODUCTS_COL)
            .where(filter=FieldFilter("active", "==", True))
        )
        return [self._product_from_dict(doc.to_dict()) for doc in query.stream()]

    def get_product(self, product_id: str) -> Product | None:
        """Recupera un producto por su ID."""
        doc = self._db.collection(PRODUCTS_COL).document(product_id).get()
        if not doc.exists:
            return None
        return self._product_from_dict(doc.to_dict())

    def update_stock(self, product_id: str, bodega: str, delta: int) -> None:
        """
        Actualiza el stock de un producto en una bodega.
        delta negativo = venta, positivo = ingreso de mercadería.
        """
        field_map = {
            "Casa 1": "stock_casa1",
            "Casa 2": "stock_casa2",
            "Casa 3": "stock_casa3",
        }
        field = field_map.get(bodega)
        if not field:
            logger.warning("Bodega desconocida: %s", bodega)
            return
        # Usamos transacción para evitar condiciones de carrera
        doc_ref = self._db.collection(PRODUCTS_COL).document(product_id)

        @self._db.transaction
        def _update(transaction):
            snapshot = doc_ref.get(transaction=transaction)
            current = snapshot.to_dict().get(field, 0)
            new_stock = max(0, current + delta)
            transaction.update(doc_ref, {field: new_stock})

        _update()
        logger.info("Stock actualizado — producto: %s, bodega: %s, delta: %d", product_id, bodega, delta)

    # ── Conversores privados ──────────────────────────────────────────────────

    @staticmethod
    def _client_from_doc(doc: DocumentSnapshot) -> Client:
        data = doc.to_dict()
        return Client(
            telegram_id=data["telegram_id"],
            name=data["name"],
            phone=data["phone"],
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
            nearest_bodega=data.get("nearest_bodega"),
        )

    @staticmethod
    def _product_from_dict(data: dict) -> Product:
        return Product(
            id=data["id"],
            name=data["name"],
            price=float(data["price"]),
            cost=float(data["cost"]),
            stock_casa1=int(data.get("stock_casa1", 0)),
            stock_casa2=int(data.get("stock_casa2", 0)),
            stock_casa3=int(data.get("stock_casa3", 0)),
            description=data.get("description", ""),
            photo_url=data.get("photo_url", ""),
        )

    @staticmethod
    def _order_from_dict(data: dict) -> Order:
        from models import DeliveryType, PaymentMethod, OrderItem
        item = OrderItem(
            product_id=data["product_id"],
            product_name=data["product_name"],
            quantity=data["quantity"],
            unit_price=data["unit_price"],
            unit_cost=data["unit_cost"],
        )
        return Order(
            id=data["id"],
            client_telegram_id=data["client_telegram_id"],
            client_name=data["client_name"],
            client_phone=data["client_phone"],
            item=item,
            delivery_type=DeliveryType(data["delivery_type"]),
            delivery_address=data.get("delivery_address", ""),
            payment_method=PaymentMethod(data["payment_method"]),
            bodega=data["bodega"],
            status=OrderStatus(data["status"]),
            shipping_cost=float(data.get("shipping_cost", 0)),
            commission=float(data.get("commission", 0)),
            vendedora_name=data.get("vendedora_name", ""),
            tracking_number=data.get("tracking_number", ""),
            receipt_file_id=data.get("receipt_file_id", ""),
            notes=data.get("notes", ""),
        )
