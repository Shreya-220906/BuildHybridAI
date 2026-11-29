from datetime import timedelta
import bcrypt
import jwt
from .clock import now
from .config import get_settings


def hash_password(p: str, rounds: int = 10) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt(rounds)).decode()


def verify_password(p: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(p.encode(), h.encode())
    except ValueError:
        return False


def create_access_token(user) -> str:
    s = get_settings()
    import datetime as dt
    exp = dt.datetime.now(dt.timezone.utc) + timedelta(minutes=s.JWT_EXPIRE_MINUTES)
    return jwt.encode({"sub": user.id, "role": user.role, "exp": exp}, s.JWT_SECRET, algorithm="HS256")


def decode_token(t: str) -> dict | None:
    try:
        return jwt.decode(t, get_settings().JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def mask_phone(p: str | None) -> str:
    if not p:
        return ""
    d = "".join(c for c in p if c.isdigit() or c == "+")
    return d[:2] + "•" * max(len(d) - 4, 2) + d[-2:]
