from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import health, ingest, leads, settings


app = FastAPI(
    title="Messy Lead Intake & Triage Pipeline",
    version="1.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://csx-wi-project-d2ea.vercel.app",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    error: RequestValidationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "detail": "Invalid request payload.",
            "errors": jsonable_encoder(error.errors()),
        },
    )


app.include_router(health.router, prefix="/api")
app.include_router(ingest.router, prefix="/api")
app.include_router(leads.router, prefix="/api/leads")
app.include_router(settings.router, prefix="/api/settings")