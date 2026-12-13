import logging
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.product import Product
from app.models.order import Order, OrderItem
from app.models.stock_movement import StockMovement
from app.models.deleted_record import DeletedRecord
from app.models.device_unit import DeviceUnit

logger = logging.getLogger(__name__)

def clean_val(val):
    if val is None: return None
    v = str(val).strip()
    return v if v else None

class SyncEngine:
    def __init__(self, local_db: Session, neon_db: Session = None):
        self.local_db = local_db
        self.neon_db = neon_db

    def sync_all(self):
        if not self.neon_db:
            logger.warning("Neon DB not available for sync. Operating offline.")
            return

        logger.info("Starting sync between local and Neon databases...")
        self._sync_deletions()
        self._sync_users()
        self._sync_products()
        try:
            self._sync_device_units()
        except Exception as exc:
            logger.warning("Device unit sync skipped: %s", exc)
            self.local_db.rollback()
            self.neon_db.rollback()
        try:
            self._sync_stock_movements()
        except Exception as exc:  # noqa: BLE001 - tabla nueva puede no existir aún en Neon
            logger.warning("Stock movement sync skipped: %s", exc)
            self.local_db.rollback()
            self.neon_db.rollback()
        self._sync_orders()
        logger.info("Sync completed successfully.")

    def _sync_deletions(self):
        """Propaga borrados físicos locales a Neon (tombstones)."""
        tombstones = self.local_db.query(DeletedRecord).all()
        if not tombstones:
            return
        for tomb in tombstones:
            if tomb.entity == "product":
                self.neon_db.query(StockMovement).filter(
                    StockMovement.product_id == tomb.entity_id
                ).delete(synchronize_session=False)
                self.neon_db.query(OrderItem).filter(
                    OrderItem.product_id == tomb.entity_id
                ).delete(synchronize_session=False)
                self.neon_db.query(Product).filter(Product.id == tomb.entity_id).delete(
                    synchronize_session=False
                )
            elif tomb.entity == "order":
                self.neon_db.query(OrderItem).filter(
                    OrderItem.order_id == tomb.entity_id
                ).delete(synchronize_session=False)
                self.neon_db.query(Order).filter(Order.id == tomb.entity_id).delete(
                    synchronize_session=False
                )
            self.local_db.delete(tomb)
        self.neon_db.commit()
        self.local_db.commit()
        logger.info("Applied %s deletion(s) to Neon", len(tombstones))

    def _sync_products(self):
        # Pull from Neon to Local
        remote_products = self.neon_db.query(Product).all()
        for rp in remote_products:
            lp = self.local_db.query(Product).filter(Product.id == rp.id).first()
            
            sku = clean_val(rp.sku)
            barcode = clean_val(rp.barcode)
            imei = clean_val(rp.imei)

            if not lp:
                # Potential conflict by SKU/Barcode/IMEI
                if sku: lp = self.local_db.query(Product).filter(Product.sku == sku).first()
                if not lp and barcode: lp = self.local_db.query(Product).filter(Product.barcode == barcode).first()
                if not lp and imei: lp = self.local_db.query(Product).filter(Product.imei == imei).first()

            if not lp:
                new_lp = Product(
                    id=rp.id, name=rp.name, description=rp.description,
                    sku=sku, barcode=barcode, imei=imei,
                    category=rp.category, price=rp.price, purchase_price=rp.purchase_price,
                    stock_quantity=rp.stock_quantity, 
                    store_id=rp.store_id or "JCEL",
                    currency=rp.currency or "NIO", # Added currency sync
                    brand=rp.brand, supplier=rp.supplier, location=rp.location,
                    notes=rp.notes, min_stock=rp.min_stock if rp.min_stock is not None else 5,
                    is_active=rp.is_active if rp.is_active is not None else True,
                    image_path=rp.image_path, created_at=rp.created_at, updated_at=rp.updated_at,
                    last_synced_at=datetime.utcnow()
                )
                self.local_db.add(new_lp)
            elif (rp.updated_at or datetime.min) > (lp.updated_at or datetime.min):
                lp.name = rp.name
                lp.description = rp.description
                lp.sku, lp.barcode, lp.imei = sku, barcode, imei
                lp.category, lp.price, lp.purchase_price = rp.category, rp.price, rp.purchase_price
                lp.stock_quantity, lp.store_id = rp.stock_quantity, rp.store_id
                lp.brand, lp.supplier, lp.location, lp.notes = rp.brand, rp.supplier, rp.location, rp.notes
                lp.min_stock = rp.min_stock if rp.min_stock is not None else 5
                lp.is_active = rp.is_active if rp.is_active is not None else True
                lp.image_path, lp.updated_at = rp.image_path, rp.updated_at
                lp.last_synced_at = datetime.utcnow()
        self.local_db.commit()

        # Push from Local to Neon
        local_products = self.local_db.query(Product).filter(
            (Product.last_synced_at == None) | (Product.updated_at > Product.last_synced_at)
        ).all()
        
        for lp in local_products:
            rp = self.neon_db.query(Product).filter(Product.id == lp.id).first()
            sku, barcode, imei = clean_val(lp.sku), clean_val(lp.barcode), clean_val(lp.imei)
            
            if not rp:
                if sku: rp = self.neon_db.query(Product).filter(Product.sku == sku).first()
                if not rp and barcode: rp = self.neon_db.query(Product).filter(Product.barcode == barcode).first()
                if not rp and imei: rp = self.neon_db.query(Product).filter(Product.imei == imei).first()

            if not rp:
                new_rp = Product(
                    id=lp.id, name=lp.name, description=lp.description,
                    sku=sku, barcode=barcode, imei=imei,
                    category=lp.category,                    price=lp.price, purchase_price=lp.purchase_price,
                    stock_quantity=lp.stock_quantity, store_id=lp.store_id,
                    currency=lp.currency, # Added currency sync
                    brand=lp.brand, supplier=lp.supplier, location=lp.location,
                    notes=lp.notes, min_stock=lp.min_stock, is_active=lp.is_active,
                    image_path=lp.image_path, created_at=lp.created_at, updated_at=lp.updated_at
                )
                self.neon_db.add(new_rp)
            elif (lp.updated_at or datetime.min) > (rp.updated_at or datetime.min):
                rp.name, rp.description = lp.name, lp.description
                rp.sku, rp.barcode, rp.imei = sku, barcode, imei
                rp.category, rp.price, rp.purchase_price = lp.category, lp.price, lp.purchase_price
                rp.stock_quantity, rp.store_id = lp.stock_quantity, lp.store_id
                rp.brand, rp.supplier, rp.location, rp.notes = lp.brand, lp.supplier, lp.location, lp.notes
                rp.min_stock, rp.is_active = lp.min_stock, lp.is_active
                rp.image_path, rp.updated_at = lp.image_path, lp.updated_at
            
            lp.last_synced_at = datetime.utcnow()
        
        self.neon_db.commit()
        self.local_db.commit()

    def _sync_stock_movements(self):
        """Sincroniza el kardex (append-only). No se modifican movimientos existentes."""
        remote_moves = self.neon_db.query(StockMovement).all()
        for rm in remote_moves:
            lm = self.local_db.query(StockMovement).filter(StockMovement.id == rm.id).first()
            if not lm:
                self.local_db.add(StockMovement(
                    id=rm.id, product_id=rm.product_id, store_id=rm.store_id,
                    user_id=rm.user_id, movement_type=rm.movement_type,
                    quantity=rm.quantity, qty_before=rm.qty_before, qty_after=rm.qty_after,
                    reason=rm.reason, reference=rm.reference, notes=rm.notes,
                    created_at=rm.created_at, updated_at=rm.updated_at,
                    last_synced_at=datetime.utcnow(),
                ))
        self.local_db.commit()

        local_moves = self.local_db.query(StockMovement).filter(
            StockMovement.last_synced_at == None  # noqa: E711
        ).all()
        for lm in local_moves:
            rm = self.neon_db.query(StockMovement).filter(StockMovement.id == lm.id).first()
            if not rm:
                self.neon_db.add(StockMovement(
                    id=lm.id, product_id=lm.product_id, store_id=lm.store_id,
                    user_id=lm.user_id, movement_type=lm.movement_type,
                    quantity=lm.quantity, qty_before=lm.qty_before, qty_after=lm.qty_after,
                    reason=lm.reason, reference=lm.reference, notes=lm.notes,
                    created_at=lm.created_at, updated_at=lm.updated_at,
                ))
            lm.last_synced_at = datetime.utcnow()

        self.neon_db.commit()
        self.local_db.commit()

    def _copy_device(self, source):
        return dict(
            id=source.id,
            product_id=source.product_id,
            store_id=source.store_id,
            imei1=source.imei1,
            imei2=source.imei2,
            serial_number=source.serial_number,
            storage=source.storage,
            color=source.color,
            battery_health=source.battery_health,
            condition_grade=source.condition_grade,
            condition_notes=source.condition_notes,
            functional_tests=source.functional_tests,
            carrier=source.carrier,
            is_unlocked=source.is_unlocked,
            activation_lock=source.activation_lock,
            accessories=source.accessories,
            warranty_period=source.warranty_period,
            purchase_price=source.purchase_price,
            sale_price=source.sale_price,
            location=source.location,
            image_path=source.image_path,
            notes=source.notes,
            status=source.status,
            qr_token=source.qr_token,
            created_at=source.created_at,
            updated_at=source.updated_at,
        )

    def _sync_device_units(self):
        """Sync physical phone records with the same last-write-wins rule."""
        remote = self.neon_db.query(DeviceUnit).all()
        for rd in remote:
            ld = self.local_db.query(DeviceUnit).filter(DeviceUnit.id == rd.id).first()
            if not ld and rd.qr_token:
                ld = self.local_db.query(DeviceUnit).filter(DeviceUnit.qr_token == rd.qr_token).first()
            if not ld:
                self.local_db.add(DeviceUnit(**self._copy_device(rd), last_synced_at=datetime.utcnow()))
            elif (rd.updated_at or datetime.min) > (ld.updated_at or datetime.min):
                for key, value in self._copy_device(rd).items():
                    if key not in ("id", "created_at"):
                        setattr(ld, key, value)
                ld.last_synced_at = datetime.utcnow()
        self.local_db.commit()

        pending = self.local_db.query(DeviceUnit).filter(
            (DeviceUnit.last_synced_at == None) | (DeviceUnit.updated_at > DeviceUnit.last_synced_at)  # noqa: E711
        ).all()
        for ld in pending:
            rd = self.neon_db.query(DeviceUnit).filter(DeviceUnit.id == ld.id).first()
            if not rd and ld.qr_token:
                rd = self.neon_db.query(DeviceUnit).filter(DeviceUnit.qr_token == ld.qr_token).first()
            if not rd:
                self.neon_db.add(DeviceUnit(**self._copy_device(ld)))
            elif (ld.updated_at or datetime.min) > (rd.updated_at or datetime.min):
                for key, value in self._copy_device(ld).items():
                    if key not in ("id", "created_at"):
                        setattr(rd, key, value)
            ld.last_synced_at = datetime.utcnow()
        self.neon_db.commit()
        self.local_db.commit()

    def _sync_users(self):
        """Sync users from Neon to Local (Profiles for login)."""
        remote_users = self.neon_db.query(User).all()
        for ru in remote_users:
            lu = self.local_db.query(User).filter(User.id == ru.id).first()
            if not lu:
                lu = self.local_db.query(User).filter(User.username == ru.username).first()
            
            if not lu:
                new_lu = User(
                    id=ru.id, username=ru.username, full_name=ru.full_name,
                    profile_picture=ru.profile_picture, hashed_password=ru.hashed_password,
                    role=ru.role, store_id=ru.store_id, is_active=ru.is_active,
                    created_at=ru.created_at, updated_at=ru.updated_at,
                    last_synced_at=datetime.utcnow()
                )
                self.local_db.add(new_lu)
            elif (ru.updated_at or datetime.min) > (lu.updated_at or datetime.min):
                lu.username = ru.username
                lu.full_name = ru.full_name
                lu.profile_picture = ru.profile_picture
                lu.hashed_password = ru.hashed_password
                lu.role = ru.role
                lu.store_id = ru.store_id
                lu.is_active = ru.is_active
                lu.updated_at = ru.updated_at
                lu.last_synced_at = datetime.utcnow()
        
        self.local_db.commit()

        # Push local User changes to Neon (e.g., profile pictures, name changes)
        local_users = self.local_db.query(User).filter(
            (User.last_synced_at == None) | (User.updated_at > User.last_synced_at)
        ).all()
        
        for lu in local_users:
            ru = self.neon_db.query(User).filter(User.id == lu.id).first()
            if not ru:
                ru = self.neon_db.query(User).filter(User.username == lu.username).first()
            
            if not ru:
                new_ru = User(
                    id=lu.id, username=lu.username, full_name=lu.full_name,
                    profile_picture=lu.profile_picture, hashed_password=lu.hashed_password,
                    role=lu.role, store_id=lu.store_id, is_active=lu.is_active,
                    created_at=lu.created_at, updated_at=lu.updated_at
                )
                self.neon_db.add(new_ru)
            elif (lu.updated_at or datetime.min) > (ru.updated_at or datetime.min):
                ru.username, ru.full_name = lu.username, lu.full_name
                ru.profile_picture, ru.hashed_password = lu.profile_picture, lu.hashed_password
                ru.role, ru.store_id = lu.role, lu.store_id
                ru.is_active, ru.updated_at = lu.is_active, lu.updated_at
            
            lu.last_synced_at = datetime.utcnow()
            
        self.neon_db.commit()
        self.local_db.commit()

    def _sync_orders(self):
        """Pull orders from Neon to Local, then push local changes to Neon."""
        # 1. Pull from Neon to Local
        remote_orders = self.neon_db.query(Order).all()
        for ro in remote_orders:
            lo = self.local_db.query(Order).filter(Order.id == ro.id).first()
            if not lo:
                new_lo = Order(
                    id=ro.id, user_id=ro.user_id, customer_name=ro.customer_name,
                    status=ro.status, payment_method=ro.payment_method,
                    total_amount=ro.total_amount, advance_payment=ro.advance_payment,
                    expected_delivery=ro.expected_delivery, is_repair=ro.is_repair,
                    store_id=ro.store_id or "JCEL",
                    currency=ro.currency,
                    seller_name=getattr(ro, "seller_name", None),
                    is_deleted=getattr(ro, "is_deleted", False),
                    created_at=ro.created_at, updated_at=ro.updated_at,
                    last_synced_at=datetime.utcnow()
                )
                self.local_db.add(new_lo)
                # Pull items for this order
                for ri in ro.items:
                    li = OrderItem(
                        id=ri.id, order_id=ri.order_id, product_id=ri.product_id,
                        quantity=ri.quantity, unit_price=ri.unit_price,
                        custom_name=ri.custom_name, color=ri.color, storage=ri.storage, 
                        battery_health=ri.battery_health, condition=ri.condition,
                        fault=ri.fault, imei_serial=ri.imei_serial, 
                        device_unit_id=getattr(ri, "device_unit_id", None),
                        passcode=ri.passcode, accessories=ri.accessories,
                        is_recharge=ri.is_recharge, operator=ri.operator, 
                        phone_number=ri.phone_number, warranty_period=ri.warranty_period
                    )
                    self.local_db.add(li)
            elif (ro.updated_at or datetime.min) > (lo.updated_at or datetime.min):
                lo.status, lo.updated_at = ro.status, ro.updated_at
                lo.currency, lo.store_id = ro.currency, ro.store_id
                if hasattr(ro, "seller_name"):
                    lo.seller_name = ro.seller_name
                if hasattr(ro, "is_deleted"):
                    lo.is_deleted = ro.is_deleted
                lo.last_synced_at = datetime.utcnow()
        self.local_db.commit()

        # 2. Push from Local to Neon
        local_orders = self.local_db.query(Order).filter(
            (Order.last_synced_at == None) | (Order.updated_at > Order.last_synced_at)
        ).all()

        for lo in local_orders:
            ro = self.neon_db.query(Order).filter(Order.id == lo.id).first()
            if not ro:
                new_ro = Order(
                    id=lo.id, user_id=lo.user_id, customer_name=lo.customer_name,
                    status=lo.status, payment_method=lo.payment_method,
                    total_amount=lo.total_amount, advance_payment=lo.advance_payment,
                    expected_delivery=lo.expected_delivery, is_repair=lo.is_repair,
                    store_id=lo.store_id, currency=lo.currency,
                    seller_name=getattr(lo, "seller_name", None),
                    is_deleted=lo.is_deleted, # Sync deletion flag
                    created_at=lo.created_at, updated_at=lo.updated_at
                )
                self.neon_db.add(new_ro)
                # Pushing items is already handled by relationship cascade if configured,
                # but let's be explicit to avoid issues with fresh DBs.
                for li in lo.items:
                    ri_exist = self.neon_db.query(OrderItem).filter(OrderItem.id == li.id).first()
                    if not ri_exist:
                        ri = OrderItem(
                            id=li.id, order_id=li.order_id, product_id=li.product_id,
                            quantity=li.quantity, unit_price=li.unit_price,
                            custom_name=li.custom_name, color=li.color, storage=li.storage, 
                            battery_health=li.battery_health, condition=li.condition,
                            fault=li.fault, imei_serial=li.imei_serial, 
                            device_unit_id=getattr(li, "device_unit_id", None),
                            passcode=li.passcode, accessories=li.accessories,
                            is_recharge=li.is_recharge, operator=li.operator, 
                            phone_number=li.phone_number, warranty_period=li.warranty_period
                        )
                        self.neon_db.add(ri)
            else:
                ro.status, ro.updated_at = lo.status, lo.updated_at
                ro.currency, ro.store_id = lo.currency, lo.store_id
                if hasattr(lo, "seller_name"):
                    ro.seller_name = lo.seller_name
                if hasattr(lo, "is_deleted"):
                    ro.is_deleted = lo.is_deleted
            lo.last_synced_at = datetime.utcnow()

        self.neon_db.commit()
        self.local_db.commit()
