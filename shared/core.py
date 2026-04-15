import time
import uuid
import logging
from fastapi import Request

logger = logging.getLogger("shared")

def setup_logging(logger_name: str):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    return logging.getLogger(logger_name)

async def request_tracking(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or request.headers.get("X-Request-Id") or str(uuid.uuid4())[:8]
    request.state.request_id = rid
    t0 = time.monotonic()
    
    # We can infer the logger name from the app title or just use a generic one
    api_logger = logging.getLogger(request.app.title if request.app.title else "api")
    
    api_logger.info(f"[{rid}] {request.method} {request.url.path}")
    response = await call_next(request)
    ms = int((time.monotonic() - t0) * 1000)
    api_logger.info(f"[{rid}] Completed in {ms}ms → {response.status_code}")
    response.headers["X-Request-ID"] = rid
    response.headers["X-Duration-Ms"] = str(ms)
    return response
