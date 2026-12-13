from collections.abc import Generator

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core import database
from app.models.user import User
from app.services.offline_policy import mark_online


def get_db() -> Generator[Session, None, None]:
    # En producción, el dashboard debe compartir la base central de Neon.
    # Para desarrollo local sin Neon se conserva SQLite como respaldo.
    session_factory = database.NeonSessionLocal or database.LocalSessionLocal
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Not authenticated")
    # Una consulta autenticada exitosa confirma que el dashboard tiene conexión.
    # Esto mantiene correcta la alerta de 12/48 horas en el despliegue web.
    if database.NeonSessionLocal:
        try:
            mark_online()
        except OSError:
            pass
    return user


def resolve_store_scope(user: User, requested_store_id: str | None) -> str | None:
    """
    Returns effective store_id filter for queries.
    None means all stores (admin only). Non-admin always scoped to their branch.
    """
    req = (requested_store_id or "").strip() or None
    if user.role == "admin":
        return req
    home = (user.store_id or "").strip() or "JCEL"
    if req and req != home:
        raise HTTPException(
            status_code=403,
            detail="No tiene permiso para ver otra sucursal",
        )
    return home
