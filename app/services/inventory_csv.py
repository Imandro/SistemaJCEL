"""Importación y exportación CSV del inventario."""

import csv
import io
import re
import unicodedata
import uuid

from sqlalchemy import or_

from app.core.database import LocalSessionLocal
from app.models.product import Product
from app.services.inventory import record_stock_movement

EXPORT_HEADERS = [
    "Nombre",
    "Categoria",
    "Marca",
    "SKU",
    "Codigo de barras",
    "IMEI",
    "Proveedor",
    "Ubicacion",
    "Stock",
    "Stock minimo",
    "Costo",
    "Precio",
    "Moneda",
    "Sucursal",
    "Activo",
    "Notas",
]

HEADER_ALIASES = {
    "nombre": "name",
    "name": "name",
    "producto": "name",
    "categoria": "category",
    "category": "category",
    "tipo": "category",
    "marca": "brand",
    "brand": "brand",
    "sku": "sku",
    "codigo": "sku",
    "codigo de barras": "barcode",
    "codigo barras": "barcode",
    "codigo_de_barras": "barcode",
    "barcode": "barcode",
    "imei": "imei",
    "serial": "imei",
    "proveedor": "supplier",
    "supplier": "supplier",
    "ubicacion": "location",
    "location": "location",
    "stock": "stock_quantity",
    "cantidad": "stock_quantity",
    "stock_quantity": "stock_quantity",
    "stock minimo": "min_stock",
    "minimo": "min_stock",
    "min_stock": "min_stock",
    "costo": "purchase_price",
    "precio compra": "purchase_price",
    "purchase_price": "purchase_price",
    "precio": "price",
    "precio venta": "price",
    "price": "price",
    "moneda": "currency",
    "currency": "currency",
    "sucursal": "store_id",
    "tienda": "store_id",
    "store": "store_id",
    "store_id": "store_id",
    "activo": "is_active",
    "active": "is_active",
    "is_active": "is_active",
    "notas": "notes",
    "notes": "notes",
}

CATEGORY_MAP = {
    "general": "general",
    "celular": "cellphone",
    "celulares": "cellphone",
    "cellphone": "cellphone",
    "telefono": "cellphone",
    "repuesto": "spare_part",
    "repuestos": "spare_part",
    "spare_part": "spare_part",
    "pieza": "spare_part",
    "accesorio": "accessory",
    "accesorios": "accessory",
    "accessory": "accessory",
}

TRUE_VALUES = {"1", "si", "sí", "true", "yes", "activo", "activa", "y"}
FALSE_VALUES = {"0", "no", "false", "inactivo", "inactiva", "archivado", "n"}


def _norm(value):
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = text.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


# Claves normalizadas para que "stock_quantity", "stock quantity", "spare_part", etc. coincidan.
HEADER_ALIASES = {_norm(key): value for key, value in HEADER_ALIASES.items()}
CATEGORY_MAP = {_norm(key): value for key, value in CATEGORY_MAP.items()}


def _parse_int(value, label, minimum=0):
    text = str(value or "").strip().replace(" ", "")
    if not text:
        return None
    try:
        number = int(float(text))
    except ValueError as exc:
        raise ValueError(f"{label} no es un número válido: {value}") from exc
    if number < minimum:
        raise ValueError(f"{label} no puede ser menor a {minimum}")
    return number


def _parse_float(value, label):
    text = str(value or "").strip()
    if not text:
        return None
    text = re.sub(r"[^0-9,.\-]", "", text)
    if "," in text and "." in text:
        text = text.replace(",", "")
    elif "," in text:
        decimals = len(text.split(",")[-1])
        text = text.replace(",", "." if decimals <= 2 else "")
    try:
        number = float(text)
    except ValueError as exc:
        raise ValueError(f"{label} no es un número válido: {value}") from exc
    if number < 0:
        raise ValueError(f"{label} no puede ser negativo")
    return number


def _parse_bool(value):
    text = _norm(value)
    if not text:
        return None
    if text in {_norm(v) for v in TRUE_VALUES}:
        return True
    if text in {_norm(v) for v in FALSE_VALUES}:
        return False
    raise ValueError(f"valor de activo no válido: {value}")


def _parse_category(value):
    key = _norm(value)
    if not key:
        return None
    if key not in CATEGORY_MAP:
        raise ValueError(f"categoría no válida: {value}")
    return CATEGORY_MAP[key]


def product_to_row(product, include_cost=True):
    row = [
        product.name or "",
        product.category or "general",
        product.brand or "",
        product.sku or "",
        product.barcode or "",
        product.imei or "",
        product.supplier or "",
        product.location or "",
        product.stock_quantity or 0,
        product.min_stock if product.min_stock is not None else 5,
    ]
    if include_cost:
        row.append(product.purchase_price or 0)
    row.extend([
        product.price or 0,
        product.currency or "NIO",
        product.store_id or "",
        "SI" if product.is_active is not False else "NO",
        product.notes or "",
    ])
    return row


def export_products_csv(path, products, include_cost=True):
    headers = [header for header in EXPORT_HEADERS if include_cost or header != "Costo"]
    # utf-8-sig + punto y coma: se abre correctamente en Excel en español.
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(headers)
        for product in products:
            writer.writerow(product_to_row(product, include_cost=include_cost))
    return len(products)


def write_template(path):
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(EXPORT_HEADERS)
        writer.writerow([
            "Producto de ejemplo", "accessory", "Genérico", "SKU-EJEMPLO", "1234567890", "",
            "Proveedor Demo", "Estante A1", 10, 3, 100, 180, "NIO", "JCEL", "SI",
            "Fila de ejemplo: puedes borrarla antes de importar.",
        ])


def parse_inventory_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        content = handle.read()

    if not content.strip():
        raise ValueError("El archivo está vacío.")

    try:
        dialect = csv.Sniffer().sniff(content[:4096], delimiters=",;|\t")
        delimiter = dialect.delimiter
    except csv.Error:
        first_line = content.splitlines()[0] if content.splitlines() else ""
        delimiter = ";" if first_line.count(";") >= first_line.count(",") else ","

    reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)
    if reader.fieldnames is None:
        raise ValueError("No se encontró la fila de encabezados.")

    mapping = {}
    for header in reader.fieldnames:
        field = HEADER_ALIASES.get(_norm(header))
        if field and field not in mapping.values():
            mapping[header] = field

    if "name" not in mapping.values():
        raise ValueError("El archivo debe tener una columna 'Nombre'.")

    rows = []
    errors = []
    total = 0
    for raw in reader:
        total += 1
        line = reader.line_num
        normalized = {}
        for header, field in mapping.items():
            value = (raw.get(header) or "").strip()
            if value:
                normalized[field] = value

        name = normalized.get("name", "").strip()
        if not name:
            errors.append(f"Fila {line}: el nombre es obligatorio.")
            continue

        try:
            row = {"_line": line, "name": name}
            if "category" in normalized:
                row["category"] = _parse_category(normalized["category"])
            for field in ("brand", "sku", "barcode", "imei", "supplier", "location", "notes"):
                if field in normalized:
                    row[field] = normalized[field]
            if "stock_quantity" in normalized:
                row["stock_quantity"] = _parse_int(normalized["stock_quantity"], "Stock")
            if "min_stock" in normalized:
                row["min_stock"] = _parse_int(normalized["min_stock"], "Stock mínimo")
            if "purchase_price" in normalized:
                row["purchase_price"] = _parse_float(normalized["purchase_price"], "Costo")
            if "price" in normalized:
                row["price"] = _parse_float(normalized["price"], "Precio")
            if "currency" in normalized:
                currency = normalized["currency"].upper()
                if currency not in ("NIO", "USD"):
                    raise ValueError(f"moneda no válida: {normalized['currency']}")
                row["currency"] = currency
            if "store_id" in normalized:
                row["store_id"] = normalized["store_id"]
            if "is_active" in normalized:
                row["is_active"] = _parse_bool(normalized["is_active"])
        except ValueError as exc:
            errors.append(f"Fila {line}: {exc}")
            continue

        rows.append(row)

    return {"rows": rows, "errors": errors, "total": total}


def import_inventory_rows(rows, mode, default_store, is_admin, user_id=None):
    """Importa filas ya validadas. mode: create | update | upsert."""
    if mode not in {"create", "update", "upsert"}:
        raise ValueError("Modo de importación no válido.")

    default_store = default_store or "JCEL"
    db = LocalSessionLocal()
    created = updated = skipped = 0
    errors = []
    seen_keys = set()

    try:
        for row in rows:
            line = row.get("_line", "?")
            try:
                row_store = row.get("store_id")
                store = row_store or default_store
                if not is_admin:
                    store = default_store

                key_fields = [
                    (field, row.get(field))
                    for field in ("sku", "barcode", "imei")
                    if row.get(field)
                ]
                key = tuple(key_fields)
                if key:
                    if key in seen_keys:
                        skipped += 1
                        errors.append(f"Fila {line}: identificador duplicado dentro del archivo.")
                        continue
                    seen_keys.add(key)

                existing = None
                if key_fields:
                    conditions = [getattr(Product, field) == value for field, value in key_fields]
                    query = db.query(Product).filter(or_(*conditions))
                    # Un usuario solo ve su propia sucursal; admin matchea cualquiera
                    # (o la sucursal indicada en el archivo).
                    if (not is_admin) or row_store:
                        query = query.filter(Product.store_id == store)
                    existing = query.first()

                if existing is None and mode == "update":
                    skipped += 1
                    continue
                if existing is not None and mode == "create":
                    skipped += 1
                    continue

                if existing is None:
                    product = Product(
                        id=str(uuid.uuid4()),
                        name=row["name"],
                        category=row.get("category") or "general",
                        brand=row.get("brand"),
                        sku=row.get("sku"),
                        barcode=row.get("barcode"),
                        imei=row.get("imei"),
                        supplier=row.get("supplier"),
                        location=row.get("location"),
                        notes=row.get("notes"),
                        price=row.get("price") or 0.0,
                        purchase_price=(row.get("purchase_price") or 0.0) if is_admin else 0.0,
                        stock_quantity=row.get("stock_quantity") or 0,
                        min_stock=row.get("min_stock") if row.get("min_stock") is not None else 5,
                        is_active=(row.get("is_active") if is_admin and row.get("is_active") is not None else True),
                        currency=row.get("currency") or "NIO",
                        store_id=store,
                    )
                    db.add(product)
                    db.flush()
                    if product.stock_quantity:
                        record_stock_movement(
                            db, product, product.stock_quantity, "entrada",
                            reason="Importación CSV", user_id=user_id,
                            qty_before=0, qty_after=product.stock_quantity,
                        )
                    created += 1
                    continue

                # Actualización de campos presentes en el archivo
                for field in ("name", "category", "brand", "sku", "barcode", "imei",
                              "supplier", "location", "notes", "price", "min_stock", "currency"):
                    if field in row and row[field] is not None:
                        if field == "currency" and not row[field]:
                            continue
                        setattr(existing, field, row[field])
                if is_admin:
                    if "purchase_price" in row and row["purchase_price"] is not None:
                        existing.purchase_price = row["purchase_price"]
                    if "store_id" in row and row["store_id"]:
                        existing.store_id = row["store_id"]
                    if "is_active" in row and row["is_active"] is not None:
                        existing.is_active = row["is_active"]

                if "stock_quantity" in row and row["stock_quantity"] is not None:
                    before = existing.stock_quantity or 0
                    after = row["stock_quantity"]
                    if after != before:
                        existing.stock_quantity = after
                        record_stock_movement(
                            db, existing, after - before, "ajuste",
                            reason="Importación CSV", user_id=user_id,
                            qty_before=before, qty_after=after,
                        )
                updated += 1
            except Exception as exc:  # noqa: BLE001 - se reporta por fila
                errors.append(f"Fila {line}: {exc}")

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    return {
        "created": created,
        "updated": updated,
        "skipped": skipped,
        "errors": errors,
    }
