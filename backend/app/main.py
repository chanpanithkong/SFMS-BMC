"""SHF backend: REST API, WebSocket, MQTT ingestion and alert evaluation in one process (C-05)."""
import asyncio
import contextlib
import logging
import uuid

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import APIRouter, FastAPI, Request, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from redis.exceptions import RedisError
from starlette.exceptions import HTTPException

from app.api import admin, auth, cameras as camera_api, farm, firmware, irrigation, live, schedules, webhooks
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import AppError
from app.core.logs import setup_logging
from app.models import User
from app.services import sessions
from app.services.alerts import engine
from app.services.cameras import cameras
from app.services.clock import clock
from app.services.commands import publish_all_configs
from app.services.health import _offsite, _postgres, _redis, _worker, probe, watch_health
from app.services.hub import Connection, hub
from app.services.mqtt import link
from app.services.runtime import runtime
from app.services.schedules import take_due
from app.services.seed import seed

log = logging.getLogger("shf")
QUEUE_AGE = 25 * 3600  # seconds a queued message may wait (FR-ALERT-09)


async def every(seconds: float, job, name: str) -> None:
    while True:
        try:
            await job()
        except Exception:  # keep the loop alive; the next run tries again
            log.exception("%s failed", name)
        await asyncio.sleep(seconds)


class Queue:
    """Connects to the ARQ queue on first use, so the backend also starts while Redis is down."""

    pool = None

    async def __call__(self, job: str, *args) -> None:
        if self.pool is None:
            cfg = RedisSettings.from_dsn(get_settings().REDIS_URL)
            cfg.conn_retries, cfg.conn_timeout = 0, 2
            self.pool = await create_pool(cfg)
        await self.pool.enqueue_job(job, *args, _expires=QUEUE_AGE)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging("backend")
    get_settings().check()
    await seed()
    await runtime.reload()
    await engine.start()
    await cameras.reload()
    queue = Queue()
    engine.enqueue = queue
    webhooks.enqueue = queue
    link.on_ready = publish_all_configs
    started = clock.now()
    tasks = [
        asyncio.create_task(link.run()),
        asyncio.create_task(every(5, runtime.watch, "watchdog")),
        asyncio.create_task(every(0.5, take_due, "schedules")),
        asyncio.create_task(every(15, runtime.flush, "reading storage")),
        asyncio.create_task(every(30, lambda: watch_health(started), "health watch")),
        asyncio.create_task(cameras.run()),
        asyncio.create_task(every(3600, cameras.prune, "photo retention")),
    ]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        with contextlib.suppress(Exception):
            await runtime.flush(everything=True)


app = FastAPI(title="Smart Home and Farm API", version="1", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().ALLOWED_ORIGINS, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])


def _error(code: str, details=None, headers=None) -> JSONResponse:
    exc = AppError(code, details, headers)
    return JSONResponse(exc.body(), exc.status, headers=exc.headers)


@app.exception_handler(AppError)
async def app_error(_: Request, exc: AppError):
    return JSONResponse(exc.body(), exc.status, headers=exc.headers)


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
async def invalid(_: Request, exc):
    # Only field names and messages: the rejected input may contain a password
    return _error("validation_error", {".".join(str(p) for p in e["loc"] if p != "body") or "body": e["msg"] for e in exc.errors()})


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException):
    code = {401: "unauthenticated", 403: "forbidden", 422: "validation_error"}.get(exc.status_code, "not_found")
    body = AppError(code).body()
    return JSONResponse(body, exc.status_code, headers=exc.headers)


@app.exception_handler(RedisError)
async def redis_error(_: Request, exc: RedisError):
    log.error("redis not available: %s", type(exc).__name__)
    return _error("service_unavailable")


@app.exception_handler(Exception)
async def server_error(request: Request, exc: Exception):
    log.error("unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return _error("internal_error")


api = APIRouter(prefix="/api")
api.include_router(auth.router, tags=["auth"])
api.include_router(live.router, tags=["live"])
api.include_router(admin.router, tags=["admin"])
api.include_router(farm.router, tags=["house and poultry"])
api.include_router(irrigation.router, tags=["irrigation"])
api.include_router(schedules.router, tags=["schedules"])
api.include_router(firmware.router, tags=["firmware"])
api.include_router(camera_api.router, tags=["cameras"])
api.include_router(webhooks.router, tags=["webhooks"])
# __MODULE_ROUTERS__


@api.get("/health")
async def liveness():
    return {"status": "ok"}


@api.get("/health/{service}")
async def service_health(service: str):
    """Up or down of one service for Uptime Kuma (NFR-OPS-08). Nginx keeps this inside the Pi."""
    checks = {"postgres": _postgres, "redis": _redis, "worker": _worker, "mqtt": lambda: _broker(), "offsite": _offsite}
    if service not in checks:
        return _error("not_found")
    up = await probe(checks[service]) == "ok"
    return JSONResponse({"status": "ok" if up else "down"}, 200 if up else 503)


async def _broker() -> bool:
    return runtime.broker_connected


app.include_router(api)


@app.websocket("/ws")
async def websocket(ws: WebSocket, ticket: str = ""):
    """Server-to-client events only, and a ping every 2 s of silence so that clients notice a lost connection (IF-UI-02).

    The ticket is valid once, for 30 s (IF-WS-01).
    """
    if ws.headers.get("origin") not in get_settings().ALLOWED_ORIGINS:
        return await ws.close(4403)
    try:
        session = await sessions.use_ws_ticket(ticket)
    except RedisError:
        session = None
    if session is None:
        return await ws.close(4401)
    user_id, family = session
    conn = Connection(ws, user_id, family)
    hub.connections.add(conn)
    try:
        async with SessionLocal() as db:
            user = await db.get(User, user_id)
        if user is None or not user.is_active or await sessions.is_denied(uuid.uuid4().hex, family):
            return await ws.close(4401)
        await ws.accept()
        reader = asyncio.create_task(_drain(ws))
        try:
            while True:
                waiting = asyncio.create_task(conn.queue.get())
                done, _ = await asyncio.wait({waiting, reader}, timeout=2, return_when=asyncio.FIRST_COMPLETED)
                if reader in done:
                    waiting.cancel()
                    return None
                if not done:
                    waiting.cancel()
                    await ws.send_json({"event": "ping", "data": {}})
                    continue
                message = waiting.result()
                if message is None:
                    return await ws.close(4401)
                await ws.send_text(message)
        finally:
            reader.cancel()
    except Exception as exc:
        log.debug("websocket ended: %s", exc)
    finally:
        hub.connections.discard(conn)


@app.websocket("/camera-live")
async def camera_live(ws: WebSocket, ticket: str = ""):
    """Live video of one camera (FR-CAM-05), with a ticket from POST /api/cameras/{id}/live."""
    if ws.headers.get("origin") not in get_settings().ALLOWED_ORIGINS:
        return await ws.close(4403)
    view = cameras.use(ticket)
    if view is None:
        return await ws.close(4401)
    try:
        await ws.accept()
        await cameras.serve(ws, view)
    finally:
        cameras.views.discard(view)


async def _drain(ws: WebSocket) -> None:
    """Read and ignore client frames; ends when the client disconnects."""
    with contextlib.suppress(Exception):
        while (await ws.receive())["type"] != "websocket.disconnect":
            pass
