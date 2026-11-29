import logging, uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.api.router import api
from app.core.config import get_settings
from app.core.errors import register_exception_handlers

logging.basicConfig(level=logging.INFO, format='{"t":"%(asctime)s","lvl":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.db.seed import seed
    from app.db.session import SessionLocal, init_db
    from app.jobs import scheduler
    from app.services import sim_service
    st = get_settings()
    if st.JWT_SECRET.startswith("dev-only-secret") or st.JWT_SECRET in ("change-me", "") or len(st.JWT_SECRET) < 32:
        if not st.DEMO_MODE: raise RuntimeError("Refusing to start: set a strong JWT_SECRET (>=32 chars) when DEMO_MODE=false")
        logging.getLogger("s2c").warning("Weak/default JWT_SECRET in use (allowed only because DEMO_MODE=true). Set JWT_SECRET in production.")
    init_db()
    if get_settings().AUTO_SEED: seed.ensure_seeded()
    db = SessionLocal()
    try: sim_service.load_clock(db)
    finally: db.close()
    scheduler.start()
    yield
    scheduler.stop()


app = FastAPI(title="Screen2Care API", version="1.0.0", lifespan=lifespan)
s = get_settings()
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.CORS_ORIGINS.split(",") if o.strip()], allow_origin_regex=s.CORS_ORIGIN_REGEX or None,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Request-ID"])


@app.middleware("http")
async def request_id(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    resp = await call_next(request)
    resp.headers["X-Request-ID"] = rid
    return resp


register_exception_handlers(app)
app.include_router(api)
