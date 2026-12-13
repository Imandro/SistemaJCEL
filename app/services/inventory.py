"""Operaciones de inventario con auditoría (kardex)."""

from app.models.stock_movement import StockMovement


def record_stock_movement(
    db,
    product,
    delta,
    movement_type,
    reason=None,
    user_id=None,
    reference=None,
    notes=None,
    qty_before=None,
    qty_after=None,
):
    """Registra un movimiento de stock y devuelve la entidad creada.

    `delta` es la variación aplicada al stock. Si no se indican
    `qty_before`/`qty_after` se calculan a partir del producto (que debe
    reflejar ya el stock final).
    """
    before = (product.stock_quantity or 0) if qty_before is None else int(qty_before)
    after = (before + int(delta)) if qty_after is None else int(qty_after)
    movement = StockMovement(
        product_id=product.id,
        store_id=product.store_id,
        user_id=user_id,
        movement_type=movement_type,
        quantity=after - before,
        qty_before=before,
        qty_after=after,
        reason=reason,
        reference=reference,
        notes=notes,
    )
    db.add(movement)
    return movement
