"""FastAPI application entry point. Run with: uvicorn app.main:app --reload"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import get_current_user
from app.config import require_jwt_secret, settings
from app.routers import applications, auth, records
from app.service import ServiceError


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    require_jwt_secret()  # refuse to start without a signing key
    yield


app = FastAPI(title="Licensing Operations Console API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.exception_handler(ServiceError)
def refused(_request: Request, error: ServiceError) -> JSONResponse:
    """A business rule said no: return every reason so the screen can show them."""
    return JSONResponse(
        status_code=error.status,
        content={"detail": " ".join(error.messages), "messages": error.messages},
    )


# Public: login/logout. /auth/me checks the user itself.
app.include_router(auth.router, prefix="/api")

# Any signed-in user; routes that need a specific role declare it themselves.
signed_in = [Depends(get_current_user)]
app.include_router(applications.router, prefix="/api", dependencies=signed_in)
app.include_router(records.router, prefix="/api", dependencies=signed_in)


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
