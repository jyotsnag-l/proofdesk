"""One JSON log line per request. The agent will read these later."""
import json, logging, sys, time, uuid
from fastapi import Request
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException

logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(message)s")


def add_logging(app, service):
    @app.exception_handler(HTTPException)
    async def note_error(request: Request, exc: HTTPException):
        request.state.error = exc.detail  # so the reason appears in the log
        return await http_exception_handler(request, exc)

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = request_id
        start = time.perf_counter()
        status, error = 500, None
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["x-request-id"] = request_id
            return response
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            logging.info(json.dumps({
                "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "service": service,
                "request_id": request_id,
                "path": request.url.path,
                "status": status,
                "duration_ms": round((time.perf_counter() - start) * 1000),
                "error": error or getattr(request.state, "error", None),
            }))
