"""
Configuración central cargada exclusivamente desde variables de entorno.
Principio: ninguna credencial hardcodeada en el código fuente.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Final

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# ── Constantes de negocio (no credenciales) ────────────────────────────────────
COMMISSION_TIER_1: Final[float] = 3.50   # 1-5 ventas/mes
COMMISSION_TIER_2: Final[float] = 4.00   # 6-10 ventas/mes
COMMISSION_TIER_3: Final[float] = 4.50   # 11+ ventas/mes
COMMISSION_TIER_1_MAX: Final[int] = 5
COMMISSION_TIER_2_MAX: Final[int] = 10


class Settings(BaseSettings):
    """
    Todas las configuraciones provienen de variables de entorno (.env).
    Pydantic valida tipos y lanza errores claros si algo falta.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    # ── Telegram ──────────────────────────────────────────────────────────────
    BOT_TOKEN: str  #llenar en .env con el token del bot de Telegram
    ADMIN_TELEGRAM_IDS: str = "8508210113"  # admin actual francis "123456,789012" — separados por coma

    # IDs de grupos/canales de cada bodega (para notificaciones)
    BODEGA_1_CHAT_ID: str = ""
    BODEGA_2_CHAT_ID: str = ""
    BODEGA_3_CHAT_ID: str = ""

    # ── Firebase ──────────────────────────────────────────────────────────────
    FIREBASE_CREDENTIALS_JSON: str  # Contenido JSON como string (más seguro en Railway)
    FIREBASE_PROJECT_ID: str

    # ── Google Sheets ─────────────────────────────────────────────────────────
    GOOGLE_SHEETS_CREDENTIALS_JSON: str = ""  # Contenido JSON como string
    GOOGLE_SHEETS_ID: str = ""               # ID del spreadsheet de backup

    # ── Pagos ─────────────────────────────────────────────────────────────────
    USDT_WALLET_TRC20: str = ""
    USDT_WALLET_BEP20: str = ""
    BINANCE_PAY_ID: str = ""
    BANCO_PICHINCHA_CUENTA: str = ""
    BANCO_PICHINCHA_TITULAR: str = ""
    BANCO_PRODUBANCO_CUENTA: str = ""
    BANCO_PRODUBANCO_TITULAR: str = ""

    # ── Negocio ───────────────────────────────────────────────────────────────
    PRECIO_VENTA_DEFAULT: float = 25.0
    COSTO_SABANA_DEFAULT: float = 13.0
    COSTO_SERVIENTREGA: float = 4.0
    DAYS_REPOSICION: int = 5
    STOCK_SEGURIDAD: int = 5

    # ── Coordenadas de las 3 bodegas (lat,lng) ────────────────────────────────
    BODEGA_1_LAT: float = -0.2295
    BODEGA_1_LNG: float = -78.5243
    BODEGA_2_LAT: float = -0.2350
    BODEGA_2_LNG: float = -78.5180
    BODEGA_3_LAT: float = -0.2200
    BODEGA_3_LNG: float = -78.5300

    # ── Validaciones ──────────────────────────────────────────────────────────
    @field_validator("BOT_TOKEN")
    @classmethod
    def token_must_not_be_empty(cls, v: str) -> str:
        if not v or len(v) < 20:
            raise ValueError("BOT_TOKEN inválido o ausente")
        return v.strip()

    @field_validator("FIREBASE_PROJECT_ID")
    @classmethod
    def project_id_must_not_be_empty(cls, v: str) -> str:
        if not v:
            raise ValueError("FIREBASE_PROJECT_ID es requerido")
        return v.strip()

    # ── Propiedades calculadas ─────────────────────────────────────────────────
    @property
    def admin_ids(self) -> list[int]:
        """Lista de IDs de Telegram de administradores."""
        if not self.ADMIN_TELEGRAM_IDS:
            return []
        return [
            int(x.strip())
            for x in self.ADMIN_TELEGRAM_IDS.split(",")
            if x.strip().isdigit()
        ]

    @property
    def bodega_coordinates(self) -> dict[str, tuple[float, float]]:
        """Mapa bodega → (lat, lng) para cálculo de distancia."""
        return {
            "Casa 1": (self.BODEGA_1_LAT, self.BODEGA_1_LNG),
            "Casa 2": (self.BODEGA_2_LAT, self.BODEGA_2_LNG),
            "Casa 3": (self.BODEGA_3_LAT, self.BODEGA_3_LNG),
        }

    @property
    def bodega_chat_ids(self) -> dict[str, str]:
        """Mapa bodega → chat_id de Telegram para notificaciones."""
        return {
            "Casa 1": self.BODEGA_1_CHAT_ID,
            "Casa 2": self.BODEGA_2_CHAT_ID,
            "Casa 3": self.BODEGA_3_CHAT_ID,
        }

    @property
    def payment_info_text(self) -> str:
        """Texto formateado con métodos de pago disponibles."""
        lines = ["<b>Métodos de pago disponibles:</b>\n"]
        if self.USDT_WALLET_TRC20:
            lines.append(f"💎 <b>USDT TRC20:</b> <code>{self.USDT_WALLET_TRC20}</code>")
        if self.USDT_WALLET_BEP20:
            lines.append(f"💎 <b>USDT BEP20:</b> <code>{self.USDT_WALLET_BEP20}</code>")
        if self.BINANCE_PAY_ID:
            lines.append(f"🟡 <b>Binance Pay ID:</b> <code>{self.BINANCE_PAY_ID}</code>")
        if self.BANCO_PICHINCHA_CUENTA:
            lines.append(
                f"🏦 <b>Banco Pichincha:</b> <code>{self.BANCO_PICHINCHA_CUENTA}</code>"
                f" — {self.BANCO_PICHINCHA_TITULAR}"
            )
        if self.BANCO_PRODUBANCO_CUENTA:
            lines.append(
                f"🏦 <b>Produbanco:</b> <code>{self.BANCO_PRODUBANCO_CUENTA}</code>"
                f" — {self.BANCO_PRODUBANCO_TITULAR}"
            )
        return "\n".join(lines)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Instancia única de Settings (singleton via lru_cache).
    Lanza ValueError en el arranque si faltan variables requeridas.
    """
    return Settings()
