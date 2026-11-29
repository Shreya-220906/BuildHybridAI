from sqlalchemy import select
from app.core.errors import AppError
from app.core.security import create_access_token, verify_password
from app.db.models import User


def to_user_me(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "org_id": u.org_id, "org_name": u.org.name if u.org else None,
            "patient_id": u.patient_id, "language": u.language}


def authenticate(db, email: str, password: str) -> dict:
    u = db.scalar(select(User).where(User.email == email.strip().lower(), User.is_active))
    if not u or not verify_password(password, u.password_hash):
        raise AppError("UNAUTHENTICATED", "Invalid email or password", 401)
    return token_for(u)


def token_for(u: User) -> dict:
    return {"access_token": create_access_token(u), "token_type": "bearer", "user": to_user_me(u)}
