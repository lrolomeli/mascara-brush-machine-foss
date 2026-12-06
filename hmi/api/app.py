"""API HTTP del nucleo Ma1: lectura, mando restringido y WebSocket.

La API no habla Modbus: todo pasa por ``MachineService``, que es quien
valida el mando y escribe en el PLC. Asi la web y el HMI Qt comparten
exactamente las mismas reglas.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from hmi.api.auth import (
    COOKIE_SESION,
    AuthConfig,
    LoginLimiter,
    SessionSigner,
    verify_pin,
)
from hmi.core.lease import TakeResult
from hmi.core.service import CommandRejected, MachineService

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parents[1] / "web" / "static"
AREAS_VALIDAS = frozenset({"holding", "coil", "discrete"})

_STATUS_POR_CODIGO = {
    "no_control": 403,
    "remote_start_disabled": 403,
    "bad_param": 400,
    "unknown_action": 404,
    "not_in_reset": 409,
    "wrong_mode": 409,
    "servo_fault": 409,
}


class LoginIn(BaseModel):
    pin: str = Field(min_length=1, max_length=64)


class TakeIn(BaseModel):
    local: bool = False


class CommandIn(BaseModel):
    params: dict = Field(default_factory=dict)


def create_app(service: MachineService, auth: AuthConfig | None = None,
               signer: SessionSigner | None = None,
               limiter: LoginLimiter | None = None) -> FastAPI:
    """Construye la app FastAPI sobre un servicio de mando ya conectado."""
    auth = auth or AuthConfig()
    signer = signer or SessionSigner(
        auth.secret or secrets.token_hex(32), auth.session_hours * 3600)
    limiter = limiter or LoginLimiter(auth.max_attempts, auth.lockout_seconds)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        async def latido():
            while True:
                try:
                    service.tick()
                except Exception:  # noqa: BLE001 - nunca debe morir el latido
                    logger.exception("Error en el latido del mando")
                await asyncio.sleep(1.0)

        tarea = asyncio.create_task(latido())
        try:
            yield
        finally:
            tarea.cancel()

    app = FastAPI(title="Ma1", version="0.1.0", lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json")

    # --- dependencias ---
    def _client_id(request: Request) -> str | None:
        payload = signer.verify(request.cookies.get(COOKIE_SESION))
        return str(payload["sub"]) if payload else None

    def require_operator(request: Request) -> str:
        client_id = _client_id(request)
        if not client_id:
            raise HTTPException(401, "sesion no valida")
        return client_id

    def ejecutar(client_id: str, action: str, params: dict) -> dict:
        try:
            service.execute(client_id, action, params)
        except CommandRejected as exc:
            raise HTTPException(
                _STATUS_POR_CODIGO.get(exc.code, 409), exc.reason) from exc
        return {"ok": True}

    # --- cabeceras de seguridad ---
    @app.middleware("http")
    async def cabeceras(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    # --- lectura ---
    @app.get("/api/v1/health")
    def health() -> dict:
        return {
            "ok": True,
            "connected": service.snapshot().connected,
            "control": service.status()["control"],
        }

    @app.get("/api/v1/state")
    def state() -> dict:
        return service.status()

    # --- sesion ---
    @app.post("/api/v1/login")
    def login(body: LoginIn, request: Request, response: Response) -> dict:
        if not auth.operator_pin_hash:
            raise HTTPException(503, "mando no configurado: falta el PIN")
        clave = request.client.host if request.client else "desconocido"
        restante = limiter.blocked_for(clave)
        if restante > 0:
            raise HTTPException(
                429, f"demasiados intentos; espera {int(restante)} s")
        if not verify_pin(body.pin, auth.operator_pin_hash):
            limiter.fail(clave)
            raise HTTPException(401, "PIN incorrecto")
        limiter.reset(clave)
        client_id = f"op-{secrets.token_hex(4)}"
        response.set_cookie(
            COOKIE_SESION,
            signer.issue(client_id),
            httponly=True,
            samesite="strict",
            max_age=int(auth.session_hours * 3600),
            path="/",
        )
        return {"client_id": client_id, "role": "operator"}

    @app.post("/api/v1/logout")
    def logout(request: Request, response: Response) -> dict:
        client_id = _client_id(request)
        if client_id:
            service.release_control(client_id)
        response.delete_cookie(COOKIE_SESION, path="/")
        return {"ok": True}

    @app.get("/api/v1/session")
    def session(request: Request) -> dict:
        client_id = _client_id(request)
        if not client_id:
            raise HTTPException(401, "sin sesion")
        return {"client_id": client_id, "role": "operator"}

    # --- autoridad de mando ---
    @app.post("/api/v1/control/take")
    def take(body: TakeIn, client_id: str = Depends(require_operator)) -> dict:
        result = service.take_control(client_id, local=body.local)
        if result == TakeResult.REFUSED:
            raise HTTPException(409, "otro cliente tiene el mando")
        return {"result": result.value, "control": service.status()["control"]}

    @app.post("/api/v1/control/release")
    def release(client_id: str = Depends(require_operator)) -> dict:
        if not service.release_control(client_id):
            raise HTTPException(409, "no tienes el mando")
        return {"ok": True}

    @app.post("/api/v1/control/renew")
    def renew(client_id: str = Depends(require_operator)) -> dict:
        if not service.renew_control(client_id):
            raise HTTPException(409, "has perdido el mando")
        return {"ok": True}

    # --- comandos ---
    @app.post("/api/v1/commands/{action}")
    def command(action: str, body: CommandIn,
                client_id: str = Depends(require_operator)) -> dict:
        return ejecutar(client_id, action, body.params)

    # --- diagnostico ---
    @app.get("/api/v1/diagnostics/read")
    def diagnostics(area: str, address: int, count: int = 1,
                    _client_id: str = Depends(require_operator)) -> dict:
        if area not in AREAS_VALIDAS:
            raise HTTPException(400, f"area no valida: {area}")
        if not 0 <= address <= 65535 or not 1 <= count <= 16:
            raise HTTPException(400, "direccion/count fuera de rango")
        try:
            resultado = service.read_raw([{
                "label": f"{area}:{address}",
                "area": area,
                "address": address,
                "count": count,
            }])[0]
        except TimeoutError:
            raise HTTPException(504, "el PLC no ha respondido") from None
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(502, str(exc)) from exc
        return resultado

    # --- estado en vivo ---
    @app.websocket("/ws/state")
    async def ws_state(websocket: WebSocket) -> None:
        await websocket.accept()
        try:
            while True:
                await websocket.send_json(service.status())
                await asyncio.sleep(0.2)
        except (WebSocketDisconnect, RuntimeError):
            return

    # --- interfaz web ---
    if STATIC_DIR.exists():
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="web")

    return app
