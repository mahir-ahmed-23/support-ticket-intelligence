"""FastAPI entry point. Run with: uvicorn supportdesk.api:app --host 127.0.0.1."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Path as ApiPath, Query, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import __version__, service
from .auth import new_session, safe_user, token_hash, utcnow, verify_password
from .db import connect, default_db_path, initialize, transaction
from .schemas import Login, TicketCreate, TicketPatch, CommentCreate, SQLITE_MAX_INT

bearer = HTTPBearer(auto_error=False)
TicketID = Annotated[int, ApiPath(ge=1, le=SQLITE_MAX_INT)]


def create_app(db_path=None, seed=True):
    database = Path(db_path) if db_path is not None else default_db_path()

    @asynccontextmanager
    async def lifespan(application):
        initialize(application.state.db_path, seed=seed)
        yield

    api = FastAPI(
        title="Support Desk API",
        version=__version__,
        lifespan=lifespan,
        description="Local ticket workflow with fictional sample data.",
    )
    api.state.db_path = database

    @api.exception_handler(service.ServiceError)
    async def domain_error(request, exc):
        return JSONResponse(status_code=exc.status, content={"detail": exc.detail})

    def current_user(
        request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)
    ):
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise service.ServiceError(401, "Sign in to continue.")
        conn = connect(request.app.state.db_path)
        try:
            row = conn.execute(
                """SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id
                WHERE s.token_hash=? AND s.expires_at>?""",
                (token_hash(credentials.credentials), utcnow()),
            ).fetchone()
            if row is None:
                raise service.ServiceError(
                    401, "Your session is invalid or expired. Sign in again."
                )
            return safe_user(row)
        finally:
            conn.close()

    @api.get("/health")
    def health():
        return {"status": "ok", "version": __version__, "mode": "local_portfolio_demo"}

    @api.post("/auth/login")
    def login(payload: Login, request: Request):
        with transaction(request.app.state.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username=?", (payload.username,)
            ).fetchone()
            if row is None or not verify_password(payload.password, row["password_hash"]):
                raise service.ServiceError(401, "Incorrect username or password.")
            token, digest, expires = new_session()
            now = utcnow()
            conn.execute("DELETE FROM sessions WHERE expires_at<=?", (now,))
            conn.execute(
                "INSERT INTO sessions(token_hash,user_id,created_at,expires_at) VALUES (?,?,?,?)",
                (digest, row["id"], now, expires),
            )
            user = safe_user(row)
        return {"token": token, "user": user, "expires_at": expires}

    @api.post("/auth/logout")
    def logout(
        request: Request,
        credentials: HTTPAuthorizationCredentials = Depends(bearer),
        user=Depends(current_user),
    ):
        with transaction(request.app.state.db_path) as conn:
            conn.execute(
                "DELETE FROM sessions WHERE token_hash=?", (token_hash(credentials.credentials),)
            )
        return {"status": "signed_out"}

    @api.get("/auth/me")
    def me(user=Depends(current_user)):
        return {"user": user}

    @api.get("/meta")
    def meta(request: Request, user=Depends(current_user)):
        return service.metadata(request.app.state.db_path, user)

    @api.get("/tickets")
    def tickets(
        request: Request,
        search: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        category: str | None = None,
        limit: int = Query(default=25, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        user=Depends(current_user),
    ):
        return service.list_tickets(
            request.app.state.db_path, user, search, status, priority, category, limit, offset
        )

    @api.post("/tickets", status_code=201)
    def submit(payload: TicketCreate, request: Request, user=Depends(current_user)):
        return {"ticket": service.create_ticket(request.app.state.db_path, user, payload)}

    @api.get("/tickets/{ticket_id}")
    def detail(ticket_id: TicketID, request: Request, user=Depends(current_user)):
        return {"ticket": service.get_ticket(request.app.state.db_path, user, ticket_id)}

    @api.patch("/tickets/{ticket_id}")
    def change(
        ticket_id: TicketID, payload: TicketPatch, request: Request, user=Depends(current_user)
    ):
        return {"ticket": service.patch_ticket(request.app.state.db_path, user, ticket_id, payload)}

    @api.post("/tickets/{ticket_id}/comments", status_code=201)
    def comment(
        ticket_id: TicketID, payload: CommentCreate, request: Request, user=Depends(current_user)
    ):
        return {
            "ticket": service.add_comment(
                request.app.state.db_path, user, ticket_id, payload.message
            )
        }

    @api.get("/analytics")
    def insights(request: Request, user=Depends(current_user)):
        return service.analytics(request.app.state.db_path, user)

    @api.get("/model/report")
    def model_report(user=Depends(current_user)):
        if user["role"] == "requester":
            raise service.ServiceError(403, "Model evaluation is available to support staff only.")
        try:
            from .predictor import get_model_report

            return get_model_report()
        except Exception:
            return {
                "status": "unavailable",
                "message": "A validated model report is not available yet. Manual ticket handling remains available.",
            }

    return api


app = create_app()
