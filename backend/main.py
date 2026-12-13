from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_neon_db
from app.models.product import Product

# This FastAPI app serves as a Sync Gateway.
# Desktop clients can send their local offline changes here instead of connecting
# directly to Neon, which saves DB connections and centralizes conflict resolution.

app = FastAPI(title="Sistema Dashboard Sync Gateway")

@app.get("/")
def health_check():
    return {"status": "ok", "service": "sync-gateway"}

@app.get("/api/v1/products/sync")
def pull_products(last_sync: str = None, db: Session = Depends(get_neon_db)):
    # Basic pull endpoint returning all products modified since last_sync
    query = db.query(Product)
    if last_sync:
        query = query.filter(Product.updated_at > last_sync)
    products = query.all()
    return [{"id": p.id, "name": p.name, "sku": p.sku, "price": p.price, "currency": p.currency, "stock": p.stock_quantity, "updated_at": p.updated_at} for p in products]

@app.post("/api/v1/products/sync")
def push_products(products: list[dict], db: Session = Depends(get_neon_db)):
    # Basic push endpoint receiving local modifications
    for p_data in products:
        p = db.query(Product).filter(Product.id == p_data['id']).first()
        if not p:
            new_p = Product(
                id=p_data['id'], name=p_data['name'], sku=p_data['sku'],
                price=p_data['price'], currency=p_data.get('currency', 'NIO'), stock_quantity=p_data['stock']
            )
            db.add(new_p)
        else:
            # simple last-write-wins based on updated_at could be implemented here
            p.name = p_data.get('name', p.name)
            p.price = p_data.get('price', p.price)
            p.currency = p_data.get('currency', p.currency)
            p.stock_quantity = p_data.get('stock', p.stock_quantity)
    db.commit()
    return {"status": "success", "synced_count": len(products)}
