from fastapi import APIRouter
from app.api.v1 import cases, core_routes, ops, patients, workflow

api = APIRouter(prefix="/api/v1")
for m in (core_routes, patients, cases, workflow, ops):
    api.include_router(m.r)
