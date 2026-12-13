from pydantic import BaseModel, Field


class LoginBody(BaseModel):
    username: str
    password: str


class UserPublic(BaseModel):
    id: str
    username: str
    full_name: str | None
    role: str
    store_id: str


class ProductOut(BaseModel):
    id: str
    name: str
    sku: str | None
    barcode: str | None
    category: str | None
    price: float
    stock_quantity: int
    store_id: str


class RepairItemOut(BaseModel):
    id: str
    device_unit_id: str | None = None
    custom_name: str | None
    quantity: int
    unit_price: float
    fault: str | None
    imei_serial: str | None
    color: str | None
    storage: str | None


class RepairOrderOut(BaseModel):
    id: str
    created_at: str | None = None
    customer_name: str
    status: str
    payment_method: str
    total_amount: float
    advance_payment: float
    store_id: str
    currency: str | None
    is_repair: bool
    items: list[RepairItemOut] = Field(default_factory=list)


class ProductDetailOut(ProductOut):
    description: str | None = None
    imei: str | None = None
    brand: str | None = None
    supplier: str | None = None
    location: str | None = None
    notes: str | None = None
    purchase_price: float = 0.0
    min_stock: int = 5
    currency: str = "NIO"
    is_active: bool = True


class DeviceUnitOut(BaseModel):
    id: str
    product_id: str
    product_name: str | None = None
    store_id: str
    imei1: str | None = None
    imei2: str | None = None
    serial_number: str | None = None
    storage: str | None = None
    color: str | None = None
    battery_health: int | None = None
    condition_grade: str | None = None
    condition_notes: str | None = None
    functional_tests: dict[str, bool] | None = None
    carrier: str | None = None
    is_unlocked: bool = False
    activation_lock: bool = False
    accessories: str | None = None
    warranty_period: str | None = None
    purchase_price: float | None = None
    sale_price: float | None = None
    location: str | None = None
    notes: str | None = None
    status: str
    qr_token: str


class ProductIn(BaseModel):
    name: str
    sku: str | None = None
    barcode: str | None = None
    imei: str | None = None
    category: str = "general"
    brand: str | None = None
    supplier: str | None = None
    location: str | None = None
    description: str | None = None
    notes: str | None = None
    price: float = 0.0
    purchase_price: float = 0.0
    stock_quantity: int = 0
    min_stock: int = 5
    currency: str = "NIO"
    store_id: str | None = None
    is_active: bool = True


class StockAdjustIn(BaseModel):
    """Ajuste de stock: usa `qty_after` (ajuste a valor final) o `delta` (+/-)."""

    qty_after: int | None = None
    delta: int | None = None
    movement_type: str = "ajuste"  # entrada, salida, ajuste
    reason: str | None = None


class OrderItemIn(BaseModel):
    product_id: str
    device_unit_id: str | None = None
    quantity: int = 1
    unit_price: float = 0.0
    product_name_custom: str | None = None
    color: str | None = None
    storage: str | None = None
    battery_health: str | None = None
    condition: str | None = None
    warranty_period: str | None = None
    fault: str | None = None
    imei_serial: str | None = None
    passcode: str | None = None
    accessories: str | None = None


class OrderIn(BaseModel):
    customer_name: str
    items: list[OrderItemIn]
    is_repair: bool = False
    status: str = "completed"
    payment_method: str = "Efectivo"
    advance_payment: float = 0.0
    expected_delivery: str | None = None  # ISO date/datetime opcional
    currency: str = "NIO"
    seller_name: str | None = None
    store_id: str | None = None


class OrderStatusIn(BaseModel):
    status: str


class OrderPaymentIn(BaseModel):
    advance_payment: float
    payment_method: str | None = None


class RechargeIn(BaseModel):
    operator: str
    package_name: str
    phone: str
    unit_price: float
    currency: str = "NIO"
    payment_method: str = "Efectivo"
    seller_name: str | None = None
    store_id: str | None = None


class RechargeItemOut(BaseModel):
    id: str
    order_id: str
    created_at: str | None = None
    operator: str | None = None
    phone_number: str | None = None
    package_name: str | None = None
    amount: float = 0.0
    currency: str | None = None
    payment_method: str | None = None
    seller_name: str | None = None
    store_id: str | None = None
    is_deleted: bool = False


class PortabilityIn(BaseModel):
    customer_name: str
    phone_number: str
    current_operator: str | None = None
    target_operator: str | None = None
    id_number: str | None = None
    folio: str | None = None
    amount: float = 0.0
    currency: str = "NIO"
    payment_method: str = "Efectivo"
    notes: str | None = None
    store_id: str | None = None


class PortabilityOut(BaseModel):
    id: str
    created_at: str | None = None
    store_id: str
    customer_name: str
    phone_number: str
    current_operator: str | None = None
    target_operator: str | None = None
    id_number: str | None = None
    status: str
    folio: str | None = None
    amount: float = 0.0
    currency: str | None = None
    payment_method: str | None = None
    notes: str | None = None
    completed_at: str | None = None


class LookupOut(BaseModel):
    product: ProductDetailOut | None = None
    device: DeviceUnitOut | None = None
    portability: PortabilityOut | None = None


class LowStockProductOut(BaseModel):
    id: str
    name: str
    store_id: str
    stock_quantity: int
    category: str | None
    sku: str | None


class ProductMarginOut(BaseModel):
    id: str
    name: str
    purchase_price: float
    sale_price: float
    unit_profit: float


class DashboardStatsOut(BaseModel):
    period: str
    period_label: str
    display_currency: str
    exchange_rate: float
    period_revenue: float
    period_orders: int
    period_items: int
    period_avg_ticket: float
    period_purchase_cost: float
    period_estimated_profit: float

    today_revenue: float
    today_orders: int
    total_revenue: float
    total_orders: int
    total_items: int
    avg_ticket: float
    total_purchase_cost: float
    estimated_profit: float
    low_stock_count: int
    low_stock_products: list[LowStockProductOut] = Field(default_factory=list)
    product_margins: list[ProductMarginOut] = Field(default_factory=list)
