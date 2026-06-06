# LineHome EC Bot 🛏️

Bot de Telegram para gestión de ventas de sábanas con Firebase Firestore y Google Sheets.

## Arquitectura

```
linenhome_bot/
├── main.py                  # Punto de entrada
├── config/
│   ├── settings.py          # Variables de entorno (pydantic-settings)
│   └── firebase_setup.py    # Inicialización Firebase
├── handlers/                # Capa de presentación (aiogram routers)
│   ├── start_handler.py     # /start + registro FSM
│   ├── order_handler.py     # Flujo de pedido completo
│   ├── admin_handler.py     # Panel de administración
│   ├── payment_handler.py   # Confirmación de entrega
│   └── catalog_handler.py   # Info y soporte
├── services/                # Lógica de negocio
│   ├── __init__.py          # ClientService, InventoryService, OrderService, CommissionService
│   └── notification_service.py
├── repositories/            # Acceso a datos
│   ├── firebase_repository.py
│   └── sheets_repository.py
├── models/                  # Dataclasses inmutables
│   └── __init__.py
├── fsm/
│   └── states.py            # Estados FSM
├── keyboards/
│   └── __init__.py          # Inline y Reply keyboards
├── middleware/
│   ├── throttling_middleware.py
│   └── logging_middleware.py
├── utils/
│   ├── validators.py        # Validación y saneamiento de inputs
│   ├── geo.py               # Haversine + bodega más cercana
│   └── formatters.py        # Formateo de mensajes
└── tests/
    └── test_business_logic.py
```

## Setup local

### 1. Clonar y crear entorno virtual

```bash
python -m venv venvDormilonec
source venvDormilonec/bin/activate   # Linux/Mac
venvDormilonec\Scripts\activate      # Windows
pip install -r requirements.txt
```

### 2. Configurar variables de entorno

```bash
cp .env.example .env
# Editar .env con tus credenciales reales
```

### 3. Configurar Firebase

1. Ve a [Firebase Console](https://console.firebase.google.com)
2. Proyecto → Configuración → Cuentas de servicio → Generar nueva clave privada
3. Copiá el contenido del JSON en `FIREBASE_CREDENTIALS_JSON` en el `.env`

### 4. Configurar Google Sheets (backup)

1. Crear una cuenta de servicio en [Google Cloud Console](https://console.cloud.google.com)
2. Habilitar la API de Google Sheets
3. Descargar el JSON de credenciales → copiarlo en `GOOGLE_SHEETS_CREDENTIALS_JSON`
4. Compartir el spreadsheet con el email de la cuenta de servicio

### 5. Estructura del spreadsheet

Crear un Google Sheets con estas pestañas (exactamente estos nombres):
- `Ventas` — columnas: Fecha, ID, Cliente, Teléfono, Producto, Cantidad, Precio, Subtotal, Envío, Total, Costo, Ganancia, Comisión, Utilidad Neta, Pago, Entrega, Bodega, Vendedora, Estado
- `Clientes` — columnas: Fecha, ID, Nombre, Teléfono, Bodega
- `Inventario` — columnas: Fecha, Bodega, Producto, Entrada, Salida, Saldo, Costo Unit.

### 6. Crear productos en Firestore

Colección `products`, documento por producto:
```json
{
  "id": "sabanas-matrimonial",
  "name": "Juego Sábanas Matrimonial",
  "price": 25.0,
  "cost": 13.0,
  "stock_casa1": 10,
  "stock_casa2": 8,
  "stock_casa3": 6,
  "description": "Juego completo: sábana encimera, bajera y funda de almohada",
  "photo_url": "",
  "active": true
}
```

### 7. Ejecutar localmente

```bash
python main.py
```

### 8. Tests

```bash
pytest tests/ -v
```

---

## Deploy en Railway (recomendado)

Railway es la opción más simple y económica (~$5/mes).

### Pasos:

1. Crear cuenta en [railway.app](https://railway.app)
2. Nuevo proyecto → Deploy from GitHub repo
3. En **Variables**: agregar todas las del `.env.example`
4. Railway detecta Python automáticamente

### Procfile (ya incluido):
```
worker: python main.py
```

### Variables de entorno en Railway:
Ir a tu proyecto → Variables → agregar cada variable del `.env.example`

**Importante:** Para `FIREBASE_CREDENTIALS_JSON` y `GOOGLE_SHEETS_CREDENTIALS_JSON`,
el valor debe ser el JSON completo en una sola línea (sin saltos de línea).

---

## Seguridad implementada

- ✅ **Credenciales**: cargadas exclusivamente desde variables de entorno
- ✅ **Validación de inputs**: todos los textos del usuario son validados y saneados
- ✅ **Rate limiting**: ThrottlingMiddleware previene flood
- ✅ **Logging seguro**: no se loguean datos personales (IDs hasheados)
- ✅ **Control de acceso**: comandos admin verifican ID en lista allowlist
- ✅ **Consultas parametrizadas**: Firestore SDK, sin concatenación de strings
- ✅ **Mínimo privilegio**: cada service solo accede a su colección
- ✅ **Modelos inmutables**: dataclasses frozen=True donde aplica

---

## Flujo del bot

```
/start → Registro (nombre → teléfono → ubicación GPS)
       → Menú principal

Ver Catálogo → Seleccionar producto → Cantidad
            → Tipo entrega (retiro / Servientrega)
            → Método de pago (transferencia / USDT / efectivo)
            → Mostrar instrucciones de pago
            → Subir comprobante (foto)
            → Notificación a admins

Admin /pendientes → Revisar comprobante → Aprobar/Rechazar
                 → Notificación a bodega
                 → Notificación a cliente

Bodega /despachar → ID pedido → N° guía
                 → Notificación a cliente

Cliente → Confirmar recepción → Pedido completado
```
