from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from app.core.errors import AppError, Forbidden
from app.core.security import decode_token
from app.db.models import User
from app.db.session import SessionLocal

bearer = HTTPBearer(auto_error=False)


def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()


def get_current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db=Depends(get_db)) -> User:
    if not cred: raise AppError("UNAUTHENTICATED", "Missing bearer token", 401)
    d = decode_token(cred.credentials)
    u = db.get(User, d["sub"]) if d else None
    if not u or not u.is_active: raise AppError("UNAUTHENTICATED", "Invalid or expired token", 401)
    return u


def require_roles(*roles):
    def dep(u: User = Depends(get_current_user)) -> User:
        if u.role not in roles: raise Forbidden(f"Requires role: {', '.join(roles)}")
        return u
    return dep


STAFF = ("CLINICIAN", "COORDINATOR", "SCREENING_WORKER", "ADMIN")
staff_user = require_roles(*STAFF)
