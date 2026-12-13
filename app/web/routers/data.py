from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.models.order import Order, OrderItem
from app.models.portability import Portability
from app.models.product import Product
from app.models.device_unit import DeviceUnit
from app.models.user import User
from app.web.deps import get_current_user, get_db, resolve_store_scope
from app.web.routers.auth import user_public
from app.web.routers.writes import _portability_out, _product_out
from app.web.schemas import (
    DashboardStatsOut,
    DeviceUnitOut,
    LookupOut,
    LowStockProductOut,
    PortabilityOut,
    ProductDetailOut,
    ProductMarginOut,
    ProductOut,
    RechargeItemOut,
    RepairItemOut,
    RepairOrderOut,
    UserPublic,
)
from app.utils.currency import currency_manager
from app.services.device_qr import extract_device_token
from app.services.offline_policy import get_status as get_offline_status

router = APIRouter(tags=["data"])


@router.get("/status")
def connection_status(user: User = Depends(get_current_user)):
    return get_offline_status()


def _device_out(device: DeviceUnit) -> DeviceUnitOut:
    import json

    try:
        functional_tests = json.loads(device.functional_tests or "")
        if not isinstance(functional_tests, dict):
            functional_tests = None
        else:
            functional_tests = {str(key): bool(value) for key, value in functional_tests.items()}
    except (TypeError, ValueError):
        functional_tests = None
    return DeviceUnitOut(
        id=device.id,
        product_id=device.product_id,
        product_name=device.product.name if device.product else None,
        store_id=device.store_id,
        imei1=device.imei1,
        imei2=device.imei2,
        serial_number=device.serial_number,
        storage=device.storage,
        color=device.color,
        battery_health=device.battery_health,
        condition_grade=device.condition_grade,
        condition_notes=device.condition_notes,
        functional_tests=functional_tests,
        carrier=device.carrier,
        is_unlocked=bool(device.is_unlocked),
        activation_lock=bool(device.activation_lock),
        accessories=device.accessories,
        warranty_period=device.warranty_period,
        purchase_price=float(device.purchase_price) if device.purchase_price is not None else None,
        sale_price=float(device.sale_price) if device.sale_price is not None else None,
        location=device.location,
        notes=device.notes,
        status=device.status,
        qr_token=device.qr_token,
    )


@router.get("/me", response_model=UserPublic)
def read_me(user: User = Depends(get_current_user)):
    return user_public(user)


@router.get("/products", response_model=list[ProductOut])
def list_products(
    store_id: str | None = Query(None, description="JCEL, JCEL 2, JCEL 3"),
    q: str | None = Query(None, description="Buscar en nombre, SKU, código"),
    category: str | None = Query(None),
    include_inactive: bool = Query(False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store = resolve_store_scope(user, store_id)
    query = db.query(Product)
    if effective_store:
        query = query.filter(Product.store_id == effective_store)
    if not include_inactive:
        query = query.filter(or_(Product.is_active == True, Product.is_active.is_(None)))  # noqa: E712
    if category:
        query = query.filter(Product.category == category)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Product.name.ilike(term),
                Product.sku.ilike(term),
                Product.barcode.ilike(term),
                Product.imei.ilike(term),
            )
        )
    rows = query.order_by(Product.name).limit(2000).all()
    return [
        ProductOut(
            id=p.id,
            name=p.name,
            sku=p.sku,
            barcode=p.barcode,
            category=p.category,
            price=p.price,
            stock_quantity=p.stock_quantity,
            store_id=p.store_id,
        )
        for p in rows
    ]


@router.get("/repairs", response_model=list[RepairOrderOut])
def list_repairs(
    store_id: str | None = Query(None),
    status: str | None = Query(None),
    qtext: str | None = Query(None, alias="q", description="Buscar por cliente, IMEI/serie o nombre de ítem"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store = resolve_store_scope(user, store_id)
    q = (
        db.query(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.product))
        .filter(Order.is_repair.is_(True))
        .filter(Order.is_deleted.is_(False))  # noqa: E712
    )
    if effective_store:
        q = q.filter(Order.store_id == effective_store)
    if status:
        q = q.filter(Order.status == status)
    if qtext and qtext.strip():
        term = f"%{qtext.strip()}%"
        q = q.join(OrderItem, OrderItem.order_id == Order.id, isouter=True).filter(
            or_(
                Order.customer_name.ilike(term),
                OrderItem.imei_serial.ilike(term),
                OrderItem.custom_name.ilike(term),
            )
        ).distinct()
    orders = q.order_by(Order.created_at.desc()).limit(500).all()
    return [_order_to_out(o) for o in orders]


@router.get("/products/{product_id}", response_model=ProductDetailOut)
def read_product(
    product_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    resolve_store_scope(user, product.store_id)  # valida alcance de sucursal
    return _product_out(product)


@router.get("/devices", response_model=list[DeviceUnitOut])
def list_devices(
    store_id: str | None = Query(None),
    q: str | None = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store = resolve_store_scope(user, store_id)
    query = db.query(DeviceUnit).options(joinedload(DeviceUnit.product))
    if effective_store:
        query = query.filter(DeviceUnit.store_id == effective_store)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.join(Product).filter(
            or_(Product.name.ilike(term), DeviceUnit.imei1.ilike(term), DeviceUnit.imei2.ilike(term), DeviceUnit.serial_number.ilike(term), DeviceUnit.status.ilike(term))
        )
    return [_device_out(row) for row in query.order_by(DeviceUnit.created_at.desc()).limit(1000).all()]


@router.get("/devices/{device_id}", response_model=DeviceUnitOut)
def read_device(device_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    device = db.query(DeviceUnit).options(joinedload(DeviceUnit.product)).filter(DeviceUnit.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    resolve_store_scope(user, device.store_id)
    return _device_out(device)


@router.get("/orders", response_model=list[RepairOrderOut])
def list_orders(
    store_id: str | None = Query(None),
    status: str | None = Query(None),
    kind: str = Query("sales", description="sales, repairs o all"),
    qtext: str | None = Query(None, alias="q", description="Buscar por cliente, IMEI/serie o nombre de ítem"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Órdenes genéricas (ventas por defecto). Reutiliza RepairOrderOut."""
    effective_store = resolve_store_scope(user, store_id)
    q = db.query(Order).options(joinedload(Order.items).joinedload(OrderItem.product))
    q = q.filter(Order.is_deleted.is_(False))  # noqa: E712
    if kind == "sales":
        q = q.filter(Order.is_repair.is_(False))  # noqa: E712
    elif kind == "repairs":
        q = q.filter(Order.is_repair.is_(True))  # noqa: E712
    if effective_store:
        q = q.filter(Order.store_id == effective_store)
    if status:
        q = q.filter(Order.status == status)
    if qtext and qtext.strip():
        term = f"%{qtext.strip()}%"
        q = q.join(OrderItem, OrderItem.order_id == Order.id, isouter=True).filter(
            or_(
                Order.customer_name.ilike(term),
                OrderItem.imei_serial.ilike(term),
                OrderItem.custom_name.ilike(term),
                OrderItem.phone_number.ilike(term),
            )
        ).distinct()
    orders = q.order_by(Order.created_at.desc()).limit(500).all()
    return [_order_to_out(o) for o in orders]


@router.get("/recharges", response_model=list[RechargeItemOut])
def list_recharges(
    store_id: str | None = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store = resolve_store_scope(user, store_id)
    q = (
        db.query(OrderItem, Order)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(OrderItem.is_recharge.is_(True))  # noqa: E712
        .filter(Order.is_deleted.is_(False))  # noqa: E712
    )
    if effective_store:
        q = q.filter(Order.store_id == effective_store)
    rows = q.order_by(Order.created_at.desc()).limit(300).all()

    out: list[RechargeItemOut] = []
    for item, order in rows:
        created = None
        if order.created_at:
            created = (
                order.created_at.isoformat()
                if isinstance(order.created_at, datetime)
                else str(order.created_at)
            )
        out.append(
            RechargeItemOut(
                id=item.id,
                order_id=order.id,
                created_at=created,
                operator=item.operator,
                phone_number=item.phone_number,
                package_name=item.custom_name,
                amount=float(item.unit_price or 0.0),
                currency=order.currency,
                payment_method=order.payment_method,
                seller_name=order.seller_name,
                store_id=order.store_id,
                is_deleted=bool(order.is_deleted),
            )
        )
    return out


@router.get("/portabilities", response_model=list[PortabilityOut])
def list_portabilities(
    store_id: str | None = Query(None),
    status: str | None = Query(None),
    q: str | None = Query(None, description="Buscar por nombre o número"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store = resolve_store_scope(user, store_id)
    query = db.query(Portability).filter(Portability.is_deleted.is_(False))  # noqa: E712
    if effective_store:
        query = query.filter(Portability.store_id == effective_store)
    if status:
        query = query.filter(Portability.status == status)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(Portability.customer_name.ilike(term), Portability.phone_number.ilike(term))
        )
    rows = query.order_by(Portability.created_at.desc()).limit(500).all()
    return [_portability_out(r) for r in rows]


@router.get("/lookup", response_model=LookupOut)
def lookup_code(
    code: str = Query(..., description="Código de barras, SKU, IMEI o número telefónico"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Resuelve un código escaneado: producto (venta/stock) o portabilidad."""
    raw = (code or "").strip()
    if not raw:
        return LookupOut()

    term = raw
    device = None
    token = extract_device_token(raw)
    if token:
        device = db.query(DeviceUnit).options(joinedload(DeviceUnit.product)).filter(DeviceUnit.qr_token == token).first()
    if not device:
        device = db.query(DeviceUnit).options(joinedload(DeviceUnit.product)).filter(
            or_(DeviceUnit.imei1 == term, DeviceUnit.imei2 == term, DeviceUnit.serial_number == term)
        ).first()
    if device:
        try:
            resolve_store_scope(user, device.store_id)
        except HTTPException:
            device = None

    product = (
        db.query(Product)
        .filter(
            or_(
                Product.barcode == term,
                Product.sku == term,
                Product.imei == term,
            )
        )
        .first()
    )
    if product and not device:
        try:
            resolve_store_scope(user, product.store_id)
        except HTTPException:
            product = None  # fuera del alcance del usuario

    portability = None
    if not product and not device:
        port_record = (
            db.query(Portability)
            .filter(
                Portability.is_deleted.is_(False),  # noqa: E712
                Portability.phone_number == term,
            )
            .first()
        )
        if port_record:
            try:
                resolve_store_scope(user, port_record.store_id)
                portability = _portability_out(port_record)
            except HTTPException:
                portability = None

    if not product and not device and not portability:
        # Búsqueda parcial de respaldo (más tolerante con el escáner).
        like = f"%{term}%"
        product = (
            db.query(Product)
            .filter(or_(Product.barcode.ilike(like), Product.sku.ilike(like), Product.imei.ilike(like)))
            .first()
        )
        if product:
            try:
                resolve_store_scope(user, product.store_id)
            except HTTPException:
                product = None

    return LookupOut(
        product=_product_out(product) if product and not device else None,
        device=_device_out(device) if device else None,
        portability=portability,
    )


def _order_to_out(o: Order) -> RepairOrderOut:
    created: str | None = None
    if o.created_at:
        created = (
            o.created_at.isoformat()
            if isinstance(o.created_at, datetime)
            else str(o.created_at)
        )
    items_out: list[RepairItemOut] = []
    for it in o.items:
        items_out.append(
            RepairItemOut(
                id=it.id,
                device_unit_id=getattr(it, "device_unit_id", None),
                custom_name=it.custom_name or (it.product.name if it.product else None),
                quantity=it.quantity,
                unit_price=it.unit_price,
                fault=it.fault,
                imei_serial=it.imei_serial,
                color=it.color,
                storage=it.storage,
            )
        )
    return RepairOrderOut(
        id=o.id,
        created_at=created,
        customer_name=o.customer_name,
        status=o.status,
        payment_method=o.payment_method,
        total_amount=o.total_amount,
        advance_payment=o.advance_payment,
        store_id=o.store_id,
        currency=o.currency,
        is_repair=o.is_repair,
        items=items_out,
    )


@router.get("/products/{product_id}/movements")
def list_product_movements(
    product_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Kardex: movimientos de stock del producto (mas reciente primero)."""
    from app.models.stock_movement import StockMovement

    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    resolve_store_scope(user, product.store_id)

    rows = (
        db.query(StockMovement)
        .filter(StockMovement.product_id == product_id)
        .order_by(StockMovement.created_at.desc())
        .limit(200)
        .all()
    )
    out = []
    for m in rows:
        created = m.created_at.isoformat() if isinstance(m.created_at, datetime) else (str(m.created_at) if m.created_at else None)
        out.append(
            {
                "id": m.id,
                "created_at": created,
                "movement_type": m.movement_type,
                "quantity": m.quantity,
                "qty_before": m.qty_before,
                "qty_after": m.qty_after,
                "reason": m.reason,
                "reference": m.reference,
                "user_id": m.user_id,
            }
        )
    return out


@router.get("/orders/{order_id}")
def read_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.product))
        .filter(Order.id == order_id)
        .first()
    )
    if not order or order.is_deleted:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    resolve_store_scope(user, order.store_id)
    return _order_to_out(order)


@router.get("/orders/{order_id}/ticket")
def order_ticket(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ticket/factura imprimible (HTML) para ventas y reparaciones."""
    import html as html_mod
    from fastapi.responses import HTMLResponse

    order = (
        db.query(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.product), joinedload(Order.user))
        .filter(Order.id == order_id)
        .first()
    )
    if not order or order.is_deleted:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    resolve_store_scope(user, order.store_id)

    def e(v):
        return html_mod.escape("" if v is None else str(v))

    sym = "US$" if (order.currency or "NIO") == "USD" else "C$"
    created = order.created_at.strftime("%d/%m/%Y %H:%M") if isinstance(order.created_at, datetime) and order.created_at else ""
    title = "RECIBO DE REPARACION" if order.is_repair else "FACTURA DE VENTA"
    rows = []
    for it in order.items:
        name = it.custom_name or (it.product.name if it.product else "Item")
        fault = f"<div class='muted'>{e(it.fault)}</div>" if it.fault else ""
        rows.append(
            "<tr><td>" + e(name) + fault + "</td>"
            "<td class='r'>" + str(int(it.quantity or 0)) + "</td>"
            "<td class='r'>" + sym + " " + f"{float(it.unit_price or 0):,.2f}" + "</td>"
            "<td class='r'>" + sym + " " + f"{float((it.quantity or 0) * (it.unit_price or 0)):,.2f}" + "</td></tr>"
        )
    total = float(order.total_amount or 0)
    advance = float(order.advance_payment or 0)
    balance = max(0.0, total - advance)
    seller = e(order.seller_name or (order.user.full_name if getattr(order, 'user', None) and order.user and order.user.full_name else (order.user.username if getattr(order, 'user', None) and order.user else "")))
    status_labels = {
        "pending": "Pendiente", "repair_in_progress": "En reparacion",
        "ready_to_deliver": "Listo para entrega", "completed": "Completado", "cancelled": "Cancelado",
    }
    status = status_labels.get(order.status, order.status or "")
    doc = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ __CODE__</title>
<style>
  body{font-family:Arial,Helvetica,sans-serif;color:#0f172a;margin:0;padding:16px;background:#f8fafc}
  .ticket{max-width:720px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:20px}
  h1{font-size:20px;margin:0;color:#1e293b} .sub{color:#64748b;font-size:13px;margin-top:4px}
  .grid{display:grid;grid-template-columns:1fr 1fr;gap:8px 16px;margin:16px 0;font-size:14px}
  .k{color:#64748b;font-size:12px;text-transform:uppercase} .v{font-weight:600}
  table{width:100%;border-collapse:collapse;font-size:14px;margin-top:8px}
  th,td{padding:8px 6px;border-bottom:1px solid #e2e8f0;text-align:left;vertical-align:top}
  th{color:#64748b;font-size:12px;text-transform:uppercase} .r{text-align:right}
  .totals{margin-top:14px;margin-left:auto;max-width:280px;font-size:14px}
  .totals div{display:flex;justify-content:space-between;padding:4px 0} .grand{font-weight:800;font-size:18px;border-top:1px solid #e2e8f0;padding-top:8px}
  .muted{color:#64748b;font-size:12px} .actions{margin-top:18px;display:flex;gap:8px}
  .btn{display:inline-block;background:#2563eb;color:#fff;border:none;padding:10px 16px;border-radius:8px;font-weight:700;cursor:pointer;text-decoration:none}
  @media print{body{background:#fff;padding:0} .ticket{border:none} .actions{display:none}}
</style></head><body><div class="ticket">
  <h1>__TITLE__</h1>
  <div class="sub">JCEL · __STORE__ · #__CODE__</div>
  <div class="grid">
    <div><div class="k">Cliente</div><div class="v">__CUSTOMER__</div></div>
    <div><div class="k">Fecha</div><div class="v">__DATE__</div></div>
    <div><div class="k">Estado</div><div class="v">__STATUS__</div></div>
    <div><div class="k">Pago</div><div class="v">__PAYMENT__</div></div>
    <div><div class="k">Atendido por</div><div class="v">__SELLER__</div></div>
    <div><div class="k">Moneda</div><div class="v">__CURRENCY__</div></div>
  </div>
  <table><thead><tr><th>Descripcion</th><th class="r">Cant.</th><th class="r">Precio</th><th class="r">Importe</th></tr></thead>
  <tbody>__ROWS__</tbody></table>
  <div class="totals">
    <div><span>Total</span><span>__TOTAL__</span></div>
    <div><span>Anticipo</span><span>__ADVANCE__</span></div>
    <div class="grand"><span>Saldo</span><span>__BALANCE__</span></div>
  </div>
  <div class="actions"><button class="btn" onclick="window.print()">Imprimir / Guardar PDF</button></div>
</div></body></html>"""
    repl = {
        "__TITLE__": title,
        "__CODE__": e(order.id[:8].upper()),
        "__STORE__": e(order.store_id),
        "__CUSTOMER__": e(order.customer_name),
        "__DATE__": e(created),
        "__STATUS__": e(status),
        "__PAYMENT__": e(order.payment_method),
        "__SELLER__": seller or "-",
        "__CURRENCY__": e(order.currency or "NIO"),
        "__ROWS__": "".join(rows) or '<tr><td colspan="4" class="muted">Sin items</td></tr>',
        "__TOTAL__": sym + " " + f"{total:,.2f}",
        "__ADVANCE__": sym + " " + f"{advance:,.2f}",
        "__BALANCE__": sym + " " + f"{balance:,.2f}",
    }
    for k, v in repl.items():
        doc = doc.replace(k, v)
    return HTMLResponse(content=doc)


@router.get("/settings/exchange-rate")
def get_exchange_rate(user: User = Depends(get_current_user)):
    return {"currency": "NIO", "exchange_rate": float(getattr(currency_manager, "exchange_rate", 36.62))}


@router.get("/stats", response_model=DashboardStatsOut)
def dashboard_stats(
    store_id: str | None = Query(None),
    period: str = Query("day", description="day, week, fortnight, month, quarter, year"),
    display_currency: str = Query("NIO", description="NIO o USD"),
    low_stock_threshold: int = Query(5, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store = resolve_store_scope(user, store_id)
    today = date.today()
    display_currency = (display_currency or "NIO").upper()
    if display_currency not in ["NIO", "USD"]:
        display_currency = "NIO"
    safe_rate = max(0.0001, float(getattr(currency_manager, "exchange_rate", 36.62)))

    days_map = {
        "day": 1,
        "week": 7,
        "fortnight": 15,
        "month": 30,
        "quarter": 90,
        "year": 365,
    }
    labels_map = {
        "day": "Día",
        "week": "Semanal",
        "fortnight": "Quincenal",
        "month": "Mensual",
        "quarter": "Trimestal",
        "year": "Anual",
    }
    period = period if period in days_map else "day"
    period_days = days_map[period]
    period_label = labels_map[period]

    start_date = today if period_days == 1 else (today.fromordinal(today.toordinal() - (period_days - 1)))
    end_date = today.fromordinal(today.toordinal() + 1)

    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.min.time())

    # --- All-time (for totals) ---
    q_orders = db.query(Order).filter(Order.status != "cancelled")
    q_products = db.query(Product).filter(
        or_(Product.is_active == True, Product.is_active.is_(None))  # noqa: E712
    )
    q_items_total = (
        db.query(OrderItem)
        .options(joinedload(OrderItem.product))
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.status != "cancelled")
    )
    q_items_completed = (
        db.query(OrderItem)
        .options(joinedload(OrderItem.product))
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.status == "completed")
    )

    if effective_store:
        q_orders = q_orders.filter(Order.store_id == effective_store)
        q_products = q_products.filter(Product.store_id == effective_store)
        q_items_total = q_items_total.filter(Order.store_id == effective_store)
        q_items_completed = q_items_completed.filter(Order.store_id == effective_store)

    all_orders = q_orders.all()
    completed_orders = [o for o in all_orders if o.status == "completed"]

    # Convert each order total into USD baseline, then to the selected display currency.
    total_revenue_usd = float(
        sum(
            (o.total_amount or 0) / safe_rate if (o.currency or "NIO") == "NIO" else (o.total_amount or 0)
            for o in completed_orders
        )
    )
    total_revenue = (
        total_revenue_usd if display_currency == "USD" else total_revenue_usd * safe_rate
    )
    total_orders = len(all_orders)
    avg_ticket = float(total_revenue / len(completed_orders)) if completed_orders else 0.0

    total_items_q = (
        db.query(func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.status != "cancelled")
    )
    if effective_store:
        total_items_q = total_items_q.filter(Order.store_id == effective_store)
    total_items_val = int(total_items_q.scalar() or 0)

    total_purchase_cost_usd = 0.0
    total_items_completed = q_items_completed.all()
    for it in total_items_completed:
        purchase_price = float(it.product.purchase_price or 0.0) if it.product else 0.0
        qty = it.quantity or 0
        # Assumption: Product purchase_price is stored in NIO. Convert to USD baseline.
        total_purchase_cost_usd += (purchase_price * qty) / safe_rate
    total_purchase_cost = (
        total_purchase_cost_usd
        if display_currency == "USD"
        else total_purchase_cost_usd * safe_rate
    )
    estimated_profit = float(total_revenue - total_purchase_cost)

    # --- Period (for range UI) ---
    period_orders_q = (
        db.query(Order)
        .filter(Order.status != "cancelled")
        .filter(Order.created_at >= start_dt)
        .filter(Order.created_at < end_dt)
    )
    if effective_store:
        period_orders_q = period_orders_q.filter(Order.store_id == effective_store)
    period_orders_all = period_orders_q.all()
    period_completed_orders = [o for o in period_orders_all if o.status == "completed"]

    period_revenue_usd = float(
        sum(
            (o.total_amount or 0) / safe_rate if (o.currency or "NIO") == "NIO" else (o.total_amount or 0)
            for o in period_completed_orders
        )
    )
    period_revenue = (
        period_revenue_usd if display_currency == "USD" else period_revenue_usd * safe_rate
    )
    period_orders = len(period_completed_orders)
    period_avg_ticket = float(period_revenue / len(period_completed_orders)) if period_completed_orders else 0.0

    q_items_period_completed = (
        db.query(OrderItem)
        .options(joinedload(OrderItem.product))
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.status == "completed")
        .filter(Order.created_at >= start_dt)
        .filter(Order.created_at < end_dt)
    )
    if effective_store:
        q_items_period_completed = q_items_period_completed.filter(Order.store_id == effective_store)

    period_purchase_cost_usd = 0.0
    period_items_qty = 0
    for it in q_items_period_completed.all():
        purchase_price = float(it.product.purchase_price or 0.0) if it.product else 0.0
        qty = it.quantity or 0
        period_purchase_cost_usd += (purchase_price * qty) / safe_rate
        period_items_qty += qty
    period_purchase_cost = (
        period_purchase_cost_usd
        if display_currency == "USD"
        else period_purchase_cost_usd * safe_rate
    )
    period_estimated_profit = float(period_revenue - period_purchase_cost)

    # --- Low stock & margins (independent of period) ---
    low_products = (
        q_products.filter(
            Product.stock_quantity <= func.coalesce(Product.min_stock, low_stock_threshold)
        )
        .order_by(Product.stock_quantity.asc(), Product.name.asc())
        .limit(300)
        .all()
    )
    low_stock_out = [
        LowStockProductOut(
            id=p.id,
            name=p.name,
            store_id=p.store_id,
            stock_quantity=p.stock_quantity,
            category=p.category,
            sku=p.sku,
        )
        for p in low_products
    ]

    margins_rows = q_products.order_by(Product.name.asc()).limit(400).all()
    product_margins: list[ProductMarginOut] = []
    for p in margins_rows:
        purchase_nio = float(p.purchase_price or 0.0)
        sale_nio = float(p.price or 0.0)
        if display_currency == "USD":
            purchase_display = purchase_nio / safe_rate
            sale_display = sale_nio / safe_rate
        else:
            purchase_display = purchase_nio
            sale_display = sale_nio

        product_margins.append(
            ProductMarginOut(
                id=p.id,
                name=p.name,
                purchase_price=purchase_display,
                sale_price=sale_display,
                unit_profit=float(sale_display - purchase_display),
            )
        )

    # Backward compatible fields (today_* maps to selected period)
    today_revenue = period_revenue
    today_orders = period_orders

    return DashboardStatsOut(
        period=period,
        period_label=period_label,
        display_currency=display_currency,
        exchange_rate=float(getattr(currency_manager, "exchange_rate", safe_rate)),
        period_revenue=float(period_revenue),
        period_orders=int(period_orders),
        period_items=int(period_items_qty),
        period_avg_ticket=float(period_avg_ticket),
        period_purchase_cost=float(period_purchase_cost),
        period_estimated_profit=float(period_estimated_profit),

        today_revenue=float(today_revenue),
        today_orders=int(today_orders),

        total_revenue=float(total_revenue),
        total_orders=int(total_orders),
        total_items=int(total_items_val),
        avg_ticket=float(avg_ticket),
        total_purchase_cost=float(total_purchase_cost),
        estimated_profit=float(estimated_profit),

        low_stock_count=len(low_stock_out),
        low_stock_products=low_stock_out,
        product_margins=product_margins,
    )
