from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    def __init__(self, code: str, message: str = "", http_status: int = 400, details: dict | None = None):
        self.code, self.message, self.http_status, self.details = code, message or code, http_status, details or {}


def NotFound(code: str, msg: str = ""):
    return AppError(code, msg or "Not found", 404)


def Forbidden(msg: str = "You do not have access to this resource"):
    return AppError("FORBIDDEN", msg, 403)


def _resp(status, code, message, details=None):
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details or {}}})


def register_exception_handlers(app: FastAPI):
    @app.exception_handler(AppError)
    async def _app(_: Request, e: AppError):
        return _resp(e.http_status, e.code, e.message, e.details)

    @app.exception_handler(RequestValidationError)
    async def _val(_: Request, e: RequestValidationError):
        errs = [{"loc": list(x["loc"]), "msg": x["msg"]} for x in e.errors()]
        return _resp(422, "VALIDATION_ERROR", "Request validation failed", {"errors": errs})

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, e: StarletteHTTPException):
        code = {401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(e.status_code, "ERROR")
        return _resp(e.status_code, code, str(e.detail))

    @app.exception_handler(Exception)
    async def _any(_: Request, e: Exception):
        import logging
        logging.getLogger("s2c").exception("unhandled")
        return _resp(500, "INTERNAL", "Internal server error")
