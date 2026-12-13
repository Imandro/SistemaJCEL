from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.security import get_password_hash, password_needs_rehash, verify_password
from app.models.user import User
from app.web.deps import get_db
from app.web.schemas import LoginBody, UserPublic

router = APIRouter(tags=["auth"])


def user_public(u: User) -> UserPublic:
    return UserPublic(
        id=u.id,
        username=u.username,
        full_name=u.full_name,
        role=u.role,
        store_id=u.store_id,
    )


@router.post("/login")
def login(
    body: LoginBody,
    request: Request,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.username == body.username.strip()).first()
    if (
        not user
        or not user.is_active
        or not verify_password(body.password, user.hashed_password)
    ):
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")
    # Migración transparente de hashes legados al nuevo formato con salt.
    if password_needs_rehash(user.hashed_password):
        try:
            user.hashed_password = get_password_hash(body.password)
            db.commit()
        except Exception:  # noqa: BLE001 - el login no debe fallar por esto
            db.rollback()
    request.session["user_id"] = user.id
    return {"user": user_public(user)}


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}
