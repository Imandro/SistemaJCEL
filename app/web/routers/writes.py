"""Endpoints de escritura del dashboard web (mobile-first).

Replican la lógica del escritorio PySide6:
- CRUD de productos con chequeo de duplicados (SKU / código / IMEI) y kardex.
- Creación de órdenes (venta / reparación) con descuento de stock auditado.
- Cambio de estados de órdenes con reentrada de stock al cancelar.
- Recargas telefónicas sobre el producto virtual RECARGA01.
- Portabilidad numérica (módulo nuevo).
- Exportación CSV de inventario (UTF-8 BOM + ";").
"""

import csv
import io
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.deleted_record import DeletedRecord
from app.models.order import Order, OrderItem
from app.models.portability import Portability
from app.models.product import Product
from app.models.device_unit import DeviceUnit
from app.models.stock_movement import StockMovement
from app.models.user import User
from app.services.inventory import record_stock_movement
from app.services.inventory_csv import EXPORT_HEADERS, product_to_row
from app.utils.currency import currency_manager
from app.services.offline_policy import is_blocked
from app.web.deps import get_current_user, get_db, resolve_store_scope
from app.web.schemas import (
    OrderIn,
    OrderPaymentIn,
    OrderStatusIn,
    PortabilityIn,
    PortabilityOut,
    ProductIn,
    RechargeIn,
    StockAdjustIn,
)

router = APIRouter(tags=["writes"])

ORDER_STATUSES = {
    "pending",
    "repair_in_progress",
    "ready_to_deliver",
    "completed",
    "cancelled",
}
PORTABILITY_STATUSES = {"pending", "in_progress", "completed", "cancelled"}
PAYMENT_METHODS = {"Efectivo", "Tarjeta", "Transferencia", "Cash", "Card", "Transfer"}

# Los productos con stock >= 9000 son virtuales/servicios: nunca drenar stock.
VIRTUAL_STOCK_THRESHOLD = 9000


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def effective_store_for_write(user: User, requested: str | None) -> str:
    """Sucursal efectiva para una escritura (nunca None: hay que guardar algo)."""
    if is_blocked():
        raise HTTPException(status_code=503, detail="Operación bloqueada: conecte internet y sincronice el sistema")
    req = (requested or "").strip() or None
    if user.role == "admin":
        return req or (user.store_id or "JCEL")
    home = (user.store_id or "").strip() or "JCEL"
    if req and req != home:
        raise HTTPException(status_code=403, detail="No tiene permiso para operar otra sucursal")
    return home


def _find_duplicate(db: Session, data: dict, exclude_id: str | None = None) -> Product | None:
    conditions = []
    for field in ("sku", "barcode", "imei"):
        value = (data.get(field) or "").strip() or None
        if value:
            conditions.append(getattr(Product, field) == value)
    if not conditions:
        return None
    query = db.query(Product).filter(or_(*conditions), Product.store_id == data.get("store_id"))
    if exclude_id:
        query = query.filter(Product.id != exclude_id)
    return query.first()


def _product_out(p: Product):
    from app.web.schemas import ProductDetailOut

    return ProductDetailOut(
        id=p.id,
        name=p.name,
        sku=p.sku,
        barcode=p.barcode,
        category=p.category,
        price=float(p.price or 0.0),
        stock_quantity=int(p.stock_quantity or 0),
        store_id=p.store_id,
        description=p.description,
        imei=p.imei,
        brand=p.brand,
        supplier=p.supplier,
        location=p.location,
        notes=p.notes,
        purchase_price=float(p.purchase_price or 0.0),
        min_stock=int(p.min_stock or 5),
        currency=p.currency or "NIO",
        is_active=p.is_active is not False,
    )


def _apply_product_data(product: Product, data: ProductIn, store_id: str) -> None:
    product.name = data.name.strip()
    product.sku = (data.sku or "").strip() or None
    product.barcode = (data.barcode or "").strip() or None
    product.imei = (data.imei or "").strip() or None
    product.category = data.category or "general"
    product.brand = (data.brand or "").strip() or None
    product.supplier = (data.supplier or "").strip() or None
    product.location = (data.location or "").strip() or None
    product.description = (data.description or "").strip() or None
    product.notes = (data.notes or "").strip() or None
    product.price = float(data.price or 0.0)
    product.purchase_price = float(data.purchase_price or 0.0)
    product.min_stock = int(data.min_stock if data.min_stock is not None else 5)
    product.currency = (data.currency or "NIO").upper()
    product.is_active = bool(data.is_active)
    product.store_id = store_id


def _portability_out(p: Portability) -> PortabilityOut:
    def iso(value):
        if not value:
            return None
        if isinstance(value, datetime):
            return value.isoformat()
        return str(value)

    return PortabilityOut(
        id=p.id,
        created_at=iso(p.created_at),
        store_id=p.store_id,
        customer_name=p.customer_name,
        phone_number=p.phone_number,
        current_operator=p.current_operator,
        target_operator=p.target_operator,
        id_number=p.id_number,
        status=p.status or "pending",
        folio=p.folio,
        amount=float(p.amount or 0.0),
        currency=p.currency,
        payment_method=p.payment_method,
        notes=p.notes,
        completed_at=iso(p.completed_at),
    )


# --------------------------------------------------------------------------- #
# Productos
# --------------------------------------------------------------------------- #
@router.post("/products")
def create_product(
    body: ProductIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    store_id = effective_store_for_write(user, body.store_id)
    if not body.name or not body.name.strip():
        raise HTTPException(status_code=400, detail="El nombre es obligatorio")

    duplicate = _find_duplicate(db, body.model_dump(), None)
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail=f"Ya existe un producto con el mismo SKU, código o IMEI: {duplicate.name}",
        )

    product = Product(
        id=str(uuid.uuid4()),
        stock_quantity=0,
        store_id=store_id,
        image_path=None,
    )
    _apply_product_data(product, body, store_id)
    product.stock_quantity = int(body.stock_quantity or 0)

    db.add(product)
    db.flush()
    if product.stock_quantity:
        record_stock_movement(
            db,
            product,
            product.stock_quantity,
            "entrada",
            reason="Inventario inicial",
            user_id=user.id,
            qty_before=0,
            qty_after=product.stock_quantity,
        )
    db.commit()
    db.refresh(product)
    return _product_out(product)


@router.put("/products/{product_id}")
def update_product(
    product_id: str,
    body: ProductIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    store_id = effective_store_for_write(user, body.store_id or product.store_id)

    duplicate = _find_duplicate(db, body.model_dump(), exclude_id=product.id)
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail=f"Ya existe otro producto con el mismo SKU, código o IMEI: {duplicate.name}",
        )

    old_stock = int(product.stock_quantity or 0)
    _apply_product_data(product, body, store_id)

    new_stock = int(body.stock_quantity or 0)
    product.stock_quantity = new_stock
    if new_stock != old_stock:
        record_stock_movement(
            db,
            product,
            new_stock - old_stock,
            "ajuste",
            reason="Edición directa de producto",
            user_id=user.id,
            qty_before=old_stock,
            qty_after=new_stock,
        )
    db.commit()
    db.refresh(product)
    return _product_out(product)


@router.post("/products/{product_id}/archive")
def archive_product(
    product_id: str,
    body: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Archivar/desarchivar (ocultar del inventario sin borrar). Solo admin."""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Solo un administrador puede archivar productos")
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    effective_store_for_write(user, product.store_id)
    product.is_active = not bool(body.get("is_active", True))
    db.commit()
    return _product_out(product)


@router.delete("/products/{product_id}")
def delete_product(
    product_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Borrado físico con tombstone (solo admin, sin historial asociado)."""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Solo un administrador puede eliminar productos")
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    effective_store_for_write(user, product.store_id)

    if db.query(OrderItem).filter(OrderItem.product_id == product.id).first():
        raise HTTPException(
            status_code=409,
            detail="El producto ya forma parte de órdenes. Archívalo para conservar el historial.",
        )
    if db.query(DeviceUnit).filter(DeviceUnit.product_id == product.id).first():
        raise HTTPException(
            status_code=409,
            detail="El producto tiene fichas de teléfonos. Archívalo para conservar la trazabilidad.",
        )
    if db.query(StockMovement).filter(StockMovement.product_id == product.id).first():
        raise HTTPException(
            status_code=409,
            detail="El producto tiene movimientos de stock auditados. Archívalo para conservar el historial.",
        )

    db.add(DeletedRecord(entity="product", entity_id=product.id))
    db.delete(product)
    db.commit()
    return {"ok": True}


@router.post("/products/{product_id}/stock")
def adjust_product_stock(
    product_id: str,
    body: StockAdjustIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    effective_store_for_write(user, product.store_id)
    if product.store_id != (user.store_id or product.store_id) and user.role != "admin":
        raise HTTPException(status_code=403, detail="No tiene permiso para ajustar otra sucursal")

    before = int(product.stock_quantity or 0)
    movement_type = body.movement_type if body.movement_type in {"entrada", "salida", "ajuste"} else "ajuste"

    if body.qty_after is not None:
        after = int(body.qty_after)
        delta = after - before
    elif body.delta is not None:
        delta = int(body.delta)
        after = before + delta
    else:
        raise HTTPException(status_code=400, detail="Indica la cantidad nueva o el delta")

    if after < 0:
        raise HTTPException(status_code=400, detail="El stock no puede quedar negativo")

    product.stock_quantity = after
    if delta != 0:
        record_stock_movement(
            db,
            product,
            delta,
            movement_type,
            reason=(body.reason or "Ajuste desde web").strip(),
            user_id=user.id,
            qty_before=before,
            qty_after=after,
        )
    db.commit()
    return _product_out(product)


# --------------------------------------------------------------------------- #
# Órdenes (ventas / reparaciones)
# --------------------------------------------------------------------------- #
@router.post("/orders")
def create_order(
    body: OrderIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not body.items:
        raise HTTPException(status_code=400, detail="La orden necesita al menos un ítem")
    store_id = effective_store_for_write(user, body.store_id)
    status = body.status if body.status in ORDER_STATUSES else (
        "pending" if body.is_repair else "completed"
    )
    payment = body.payment_method if body.payment_method in PAYMENT_METHODS else "Efectivo"

    expected_delivery = None
    if body.expected_delivery:
        raw = body.expected_delivery.strip()
        try:
            expected_delivery = datetime.fromisoformat(raw)
        except ValueError:
            try:
                expected_delivery = datetime.combine(
                    datetime.fromisoformat(raw).date(), datetime.min.time()
                )
            except ValueError:
                raise HTTPException(status_code=400, detail="Fecha de entrega inválida")

    product_ids = [i.product_id for i in body.items]
    products = {
        p.id: p
        for p in db.query(Product).filter(Product.id.in_(product_ids)).all()
    }
    device_ids = [i.device_unit_id for i in body.items if i.device_unit_id]
    devices = {
        d.id: d for d in db.query(DeviceUnit).filter(DeviceUnit.id.in_(device_ids)).all()
    } if device_ids else {}

    # Validación de stock previa (todo o nada).
    for item in body.items:
        prod = products.get(item.product_id)
        if not prod:
            raise HTTPException(status_code=400, detail=f"Producto no encontrado: {item.product_id}")
        qty = int(item.quantity or 0)
        if qty <= 0:
            raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")
        if item.device_unit_id:
            device = devices.get(item.device_unit_id)
            if not device or device.product_id != prod.id or device.store_id != store_id:
                raise HTTPException(status_code=400, detail="Equipo físico no encontrado en esta sucursal")
            if device.status != "available" or qty != 1:
                raise HTTPException(status_code=400, detail="El equipo físico no está disponible")
            continue
        stock = int(prod.stock_quantity or 0)
        if stock < VIRTUAL_STOCK_THRESHOLD and stock < qty:
            raise HTTPException(status_code=400, detail=f"Stock insuficiente para {prod.name}")

    order = Order(
        id=str(uuid.uuid4()),
        user_id=user.id,
        customer_name=(body.customer_name or "").strip() or "Cliente",
        status=status,
        payment_method=payment,
        total_amount=0.0,
        advance_payment=float(body.advance_payment or 0.0),
        expected_delivery=expected_delivery,
        is_repair=bool(body.is_repair),
        store_id=store_id,
        currency=(body.currency or "NIO").upper(),
        seller_name=(body.seller_name or "").strip() or None,
    )
    db.add(order)

    total = 0.0
    for item in body.items:
        prod = products[item.product_id]
        qty = int(item.quantity)
        unit_price = float(item.unit_price or 0.0)
        total += unit_price * qty

        stock = int(prod.stock_quantity or 0)
        if stock < VIRTUAL_STOCK_THRESHOLD:
            prod.stock_quantity = max(0, stock - qty)
            record_stock_movement(
                db,
                prod,
                prod.stock_quantity - stock,
                "salida",
                reason="Reparación" if body.is_repair else "Venta",
                user_id=user.id,
                reference=order.id,
                qty_before=stock,
                qty_after=prod.stock_quantity,
            )

        db.add(
            OrderItem(
                id=str(uuid.uuid4()),
                order_id=order.id,
                product_id=prod.id,
                device_unit_id=item.device_unit_id,
                quantity=qty,
                unit_price=unit_price,
                color=(item.color or "").strip() or None,
                storage=item.storage if item.storage not in (None, "N/A") else None,
                battery_health=item.battery_health if item.battery_health not in (None, "N/A") else None,
                condition=item.condition if item.condition not in (None, "N/A") else None,
                fault=(item.fault or "").strip() or None,
                imei_serial=(item.imei_serial or "").strip() or None,
                passcode=(item.passcode or "").strip() or None,
                accessories=(item.accessories or "").strip() or None,
                custom_name=(item.product_name_custom or "").strip() or None,
                warranty_period=(item.warranty_period or "").strip() or None,
            )
        )
        if item.device_unit_id:
            devices[item.device_unit_id].status = "sold"

    order.total_amount = total
    db.commit()
    return {"id": order.id, "total_amount": order.total_amount, "status": order.status}


def _stock_return_to(order: Order, db: Session, user: User, reason: str) -> None:
    """Reentrega (o vuelve a descontar) el stock de la orden."""
    for item in order.items:
        prod = item.product
        if prod is None:
            continue
        if item.device_unit_id:
            device = db.query(DeviceUnit).filter(DeviceUnit.id == item.device_unit_id).first()
            if device:
                device.status = "available"
        stock = int(prod.stock_quantity or 0)
        if stock >= VIRTUAL_STOCK_THRESHOLD:
            continue
        qty = int(item.quantity or 0)
        if qty <= 0:
            continue
        prod.stock_quantity = stock + qty
        record_stock_movement(
            db,
            prod,
            qty,
            "entrada",
            reason=reason,
            user_id=user.id,
            reference=order.id,
            qty_before=stock,
            qty_after=stock + qty,
        )


def _stock_recharge(order: Order, db: Session, user: User, reason: str) -> None:
    for item in order.items:
        prod = item.product
        if prod is None:
            continue
        if item.device_unit_id:
            device = db.query(DeviceUnit).filter(DeviceUnit.id == item.device_unit_id).first()
            if device:
                device.status = "sold"
        stock = int(prod.stock_quantity or 0)
        if stock >= VIRTUAL_STOCK_THRESHOLD:
            continue
        qty = int(item.quantity or 0)
        if qty <= 0:
            continue
        if stock < qty:
            raise HTTPException(
                status_code=400,
                detail=f"Stock insuficiente para reactivar {prod.name} (disponible: {stock})",
            )
        prod.stock_quantity = stock - qty
        record_stock_movement(
            db,
            prod,
            -qty,
            "salida",
            reason=reason,
            user_id=user.id,
            reference=order.id,
            qty_before=stock,
            qty_after=stock - qty,
        )


@router.post("/orders/{order_id}/status")
def change_order_status(
    order_id: str,
    body: OrderStatusIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store_for_write(user, None)
    if body.status not in ORDER_STATUSES:
        raise HTTPException(status_code=400, detail="Estado no válido")
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order or order.is_deleted:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    if user.role != "admin" and order.store_id != (user.store_id or order.store_id):
        raise HTTPException(status_code=403, detail="No tiene permiso sobre otra sucursal")

    old = order.status or "pending"
    new = body.status
    if old == new:
        return {"id": order.id, "status": new}

    try:
        if new == "cancelled":
            _stock_return_to(order, db, user, "Cancelación de venta")
        elif old == "cancelled":
            _stock_recharge(order, db, user, "Reactivación de venta")
        order.status = new
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(status_code=400, detail=f"No se pudo cambiar el estado: {exc}")
    return {"id": order.id, "status": order.status}


@router.delete("/orders/{order_id}")
def delete_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Borrado lógico de la orden + reentrada de stock (solo admin)."""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Solo un administrador puede eliminar ventas")
    effective_store_for_write(user, None)
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Orden no encontrada")

    if not order.is_deleted:
        try:
            if (order.status or "") != "cancelled":
                _stock_return_to(order, db, user, "Cancelación de venta")
            order.is_deleted = True
            order.status = "cancelled"
            db.commit()
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            raise HTTPException(status_code=400, detail=f"No se pudo eliminar: {exc}")
    return {"ok": True}


# --------------------------------------------------------------------------- #
# Recargas telefónicas
# --------------------------------------------------------------------------- #
@router.post("/recharges")
def create_recharge(
    body: RechargeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    phone = (body.phone or "").strip()
    if len(phone) < 8:
        raise HTTPException(status_code=400, detail="Ingrese un número de teléfono válido")
    price = float(body.unit_price or 0.0)
    if price <= 0:
        raise HTTPException(status_code=400, detail="El monto debe ser mayor a 0")
    if not (body.package_name or "").strip():
        raise HTTPException(status_code=400, detail="Seleccione un paquete")

    store_id = effective_store_for_write(user, body.store_id)

    virtual_prod = (
        db.query(Product)
        .filter(Product.sku == "RECARGA01", Product.store_id == store_id)
        .first()
    )
    if not virtual_prod:
        virtual_prod = Product(
            id=str(uuid.uuid4()),
            name="Recarga de Saldo",
            sku="RECARGA01",
            price=0.0,
            stock_quantity=99999,
            category="general",
            store_id=store_id,
        )
        db.add(virtual_prod)
        db.flush()

    order = Order(
        id=str(uuid.uuid4()),
        user_id=user.id,
        customer_name="Cliente de Recarga",
        status="completed",
        payment_method=body.payment_method if body.payment_method in PAYMENT_METHODS else "Efectivo",
        total_amount=price,
        store_id=store_id,
        currency=(body.currency or "NIO").upper(),
        seller_name=(body.seller_name or "").strip() or None,
    )
    db.add(order)
    db.add(
        OrderItem(
            id=str(uuid.uuid4()),
            order_id=order.id,
            product_id=virtual_prod.id,
            custom_name=f"{body.operator} - {body.package_name.strip()}",
            quantity=1,
            unit_price=price,
            is_recharge=True,
            operator=body.operator,
            phone_number=phone,
        )
    )
    db.commit()
    return {"id": order.id, "total_amount": order.total_amount}


# --------------------------------------------------------------------------- #
# Configuración
# --------------------------------------------------------------------------- #
@router.post("/settings/exchange-rate")
def update_exchange_rate(
    body: dict,
    user: User = Depends(get_current_user),
):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Solo un administrador puede cambiar la tasa")
    effective_store_for_write(user, None)
    try:
        rate = float(body.get("exchange_rate"))
    except Exception:
        raise HTTPException(status_code=400, detail="Tasa inválida")
    if rate <= 0:
        raise HTTPException(status_code=400, detail="La tasa debe ser mayor a 0")
    currency_manager.update_exchange_rate(rate)
    return {"exchange_rate": float(currency_manager.exchange_rate)}


# --------------------------------------------------------------------------- #
# Portabilidad (módulo nuevo)
# --------------------------------------------------------------------------- #
@router.post("/portabilities")
def create_portability(
    body: PortabilityIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    phone = (body.phone_number or "").strip()
    if len(phone) < 8:
        raise HTTPException(status_code=400, detail="Ingrese un número de teléfono válido")
    if not (body.customer_name or "").strip():
        raise HTTPException(status_code=400, detail="El nombre del cliente es obligatorio")

    store_id = effective_store_for_write(user, body.store_id)
    record = Portability(
        id=str(uuid.uuid4()),
        store_id=store_id,
        user_id=user.id,
        customer_name=body.customer_name.strip(),
        phone_number=phone,
        current_operator=(body.current_operator or "").strip() or None,
        target_operator=(body.target_operator or "").strip() or None,
        id_number=(body.id_number or "").strip() or None,
        folio=(body.folio or "").strip() or None,
        amount=float(body.amount or 0.0),
        currency=(body.currency or "NIO").upper(),
        payment_method=body.payment_method if body.payment_method in PAYMENT_METHODS else "Efectivo",
        notes=(body.notes or "").strip() or None,
        status="pending",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _portability_out(record)


@router.put("/portabilities/{portability_id}")
def update_portability(
    portability_id: str,
    body: PortabilityIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.query(Portability).filter(Portability.id == portability_id).first()
    if not record or record.is_deleted:
        raise HTTPException(status_code=404, detail="Portabilidad no encontrada")
    effective_store_for_write(user, record.store_id)
    if user.role != "admin" and record.store_id != (user.store_id or record.store_id):
        raise HTTPException(status_code=403, detail="No tiene permiso sobre otra sucursal")

    phone = (body.phone_number or "").strip()
    if len(phone) < 8:
        raise HTTPException(status_code=400, detail="Ingrese un número de teléfono válido")
    if not (body.customer_name or "").strip():
        raise HTTPException(status_code=400, detail="El nombre del cliente es obligatorio")

    record.customer_name = body.customer_name.strip()
    record.phone_number = phone
    record.current_operator = (body.current_operator or "").strip() or None
    record.target_operator = (body.target_operator or "").strip() or None
    record.id_number = (body.id_number or "").strip() or None
    record.folio = (body.folio or "").strip() or None
    record.amount = float(body.amount or 0.0)
    record.currency = (body.currency or "NIO").upper()
    record.payment_method = body.payment_method if body.payment_method in PAYMENT_METHODS else "Efectivo"
    record.notes = (body.notes or "").strip() or None
    db.commit()
    db.refresh(record)
    return _portability_out(record)


@router.post("/portabilities/{portability_id}/status")
def change_portability_status(
    portability_id: str,
    body: OrderStatusIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store_for_write(user, None)
    if body.status not in PORTABILITY_STATUSES:
        raise HTTPException(status_code=400, detail="Estado no válido")
    record = db.query(Portability).filter(Portability.id == portability_id).first()
    if not record or record.is_deleted:
        raise HTTPException(status_code=404, detail="Portabilidad no encontrada")
    if user.role != "admin" and record.store_id != (user.store_id or record.store_id):
        raise HTTPException(status_code=403, detail="No tiene permiso sobre otra sucursal")

    record.status = body.status
    if body.status == "completed":
        record.completed_at = datetime.utcnow()
    db.commit()
    return _portability_out(record)


@router.delete("/portabilities/{portability_id}")
def delete_portability(
    portability_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Solo un administrador puede eliminar registros")
    effective_store_for_write(user, None)
    record = db.query(Portability).filter(Portability.id == portability_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Portabilidad no encontrada")
    record.is_deleted = True
    db.commit()
    return {"ok": True}


# --------------------------------------------------------------------------- #

@router.post("/orders/{order_id}/payment")
def update_order_payment(
    order_id: str,
    body: OrderPaymentIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store_for_write(user, None)
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order or order.is_deleted:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    if user.role != "admin" and order.store_id != (user.store_id or order.store_id):
        raise HTTPException(status_code=403, detail="No tiene permiso sobre otra sucursal")

    amount = float(body.advance_payment)
    if amount < 0:
        raise HTTPException(status_code=400, detail="El abono no puede ser negativo")
    order.advance_payment = amount
    if body.payment_method and body.payment_method in PAYMENT_METHODS:
        order.payment_method = body.payment_method
    db.commit()
    balance = max(0.0, float(order.total_amount or 0) - float(order.advance_payment or 0))
    return {"id": order.id, "advance_payment": order.advance_payment, "balance": balance}


# Exportación CSV
# --------------------------------------------------------------------------- #
@router.get("/export/products.csv")
def export_products_csv(
    store_id: str | None = None,
    include_cost: bool = True,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store = resolve_store_scope(user, store_id)
    query = db.query(Product)
    if effective_store:
        query = query.filter(Product.store_id == effective_store)
    products = query.order_by(Product.name).all()

    headers = [h for h in EXPORT_HEADERS if include_cost or h != "Costo"]
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(headers)
    for product in products:
        writer.writerow(product_to_row(product, include_cost=include_cost))

    # utf-8-sig: Excel en español abre tildes correctamente.
    payload = "\ufeff" + buffer.getvalue()
    return Response(
        content=payload,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="inventario_{(effective_store or "todas").replace(" ", "_")}.csv"'
        },
    )


@router.get("/export/orders.csv")
def export_orders_csv(
    store_id: str | None = None,
    kind: str = "all",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store = resolve_store_scope(user, store_id)
    q = db.query(Order).filter(Order.is_deleted.is_(False))  # noqa: E712
    if effective_store:
        q = q.filter(Order.store_id == effective_store)
    if kind == "sales":
        q = q.filter(Order.is_repair.is_(False))  # noqa: E712
    elif kind == "repairs":
        q = q.filter(Order.is_repair.is_(True))  # noqa: E712
    rows = q.order_by(Order.created_at.desc()).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["Fecha", "Tipo", "Cliente", "Estado", "Pago", "Total", "Anticipo", "Saldo", "Moneda", "Sucursal", "Vendedor", "ID"])
    for o in rows:
        created = o.created_at.strftime("%Y-%m-%d %H:%M") if isinstance(o.created_at, datetime) and o.created_at else ""
        total = float(o.total_amount or 0)
        advance = float(o.advance_payment or 0)
        writer.writerow([
            created,
            "Reparacion" if o.is_repair else "Venta",
            o.customer_name or "",
            o.status or "",
            o.payment_method or "",
            f"{total:.2f}",
            f"{advance:.2f}",
            f"{max(0.0, total-advance):.2f}",
            o.currency or "NIO",
            o.store_id or "",
            o.seller_name or "",
            o.id,
        ])
    payload = "\ufeff" + buffer.getvalue()
    name = f"ordenes_{(effective_store or 'todas').replace(' ', '_')}.csv"
    return Response(content=payload, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/export/recharges.csv")
def export_recharges_csv(
    store_id: str | None = None,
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
    rows = q.order_by(Order.created_at.desc()).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["Fecha", "Operador", "Paquete", "Telefono", "Monto", "Moneda", "Pago", "Vendedor", "Sucursal"])
    for item, order in rows:
        created = order.created_at.strftime("%Y-%m-%d %H:%M") if isinstance(order.created_at, datetime) and order.created_at else ""
        writer.writerow([
            created,
            item.operator or "",
            item.custom_name or "",
            item.phone_number or "",
            f"{float(item.unit_price or 0):.2f}",
            order.currency or "NIO",
            order.payment_method or "",
            order.seller_name or "",
            order.store_id or "",
        ])
    payload = "\ufeff" + buffer.getvalue()
    name = f"recargas_{(effective_store or 'todas').replace(' ', '_')}.csv"
    return Response(content=payload, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/export/portabilities.csv")
def export_portabilities_csv(
    store_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_store = resolve_store_scope(user, store_id)
    q = db.query(Portability).filter(Portability.is_deleted.is_(False))  # noqa: E712
    if effective_store:
        q = q.filter(Portability.store_id == effective_store)
    rows = q.order_by(Portability.created_at.desc()).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["Fecha", "Cliente", "Numero", "Origen", "Destino", "Cedula", "Folio", "Estado", "Monto", "Moneda", "Pago", "Sucursal", "Notas"])
    for p in rows:
        created = p.created_at.strftime("%Y-%m-%d %H:%M") if isinstance(p.created_at, datetime) and p.created_at else ""
        writer.writerow([
            created,
            p.customer_name or "",
            p.phone_number or "",
            p.current_operator or "",
            p.target_operator or "",
            p.id_number or "",
            p.folio or "",
            p.status or "",
            f"{float(p.amount or 0):.2f}",
            p.currency or "NIO",
            p.payment_method or "",
            p.store_id or "",
            (p.notes or "").replace("\n", " "),
        ])
    payload = "\ufeff" + buffer.getvalue()
    name = f"portabilidades_{(effective_store or 'todas').replace(' ', '_')}.csv"
    return Response(content=payload, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})
