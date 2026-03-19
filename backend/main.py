import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.projects import router as projects_router
from backend.api.simulations import router as simulations_router
from backend.api.reports import router as reports_router
from backend.api.validate import router as validate_router
from backend.api.suggest import router as suggest_router
from backend.api.direct_simulate import router as direct_simulate_router
from backend.api.quickscan import router as quickscan_router
from backend.api.cascade import router as cascade_router
from backend.api.benchmarks import router as benchmarks_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

APP_VERSION = "0.1.0"

REQUIRED_ENV_VARS = [
    "OPENAI_API_KEY",
    "ZEP_API_KEY",
    "AGENT_MODEL",
    "REPORT_MODEL",
]


def _load_settings():
    """Load and validate environment variables. Returns settings dict or exits."""
    import os
    from dotenv import load_dotenv

    load_dotenv()

    missing = []
    present = {}
    for var in REQUIRED_ENV_VARS:
        value = os.getenv(var)
        if not value:
            missing.append(var)
            logger.error("Missing required environment variable: %s", var)
        else:
            present[var] = value

    if missing:
        logger.critical(
            "Startup aborted. The following required environment variables are not set: %s",
            ", ".join(missing),
        )
        sys.exit(1)

    logger.info("All required environment variables are present.")
    return present


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan handler: validate env vars on startup, initialise Zep client."""
    import os

    settings = _load_settings()
    app.state.settings = settings

    # Initialise the Zep client once at startup and store on app.state for reuse.
    zep_api_key = os.environ.get("ZEP_API_KEY")
    if zep_api_key:
        try:
            from zep_cloud.client import AsyncZep  # type: ignore

            app.state.zep_client = AsyncZep(api_key=zep_api_key)
            logger.info("Zep client initialised successfully.")
        except Exception as exc:  # noqa: BLE001
            app.state.zep_client = None
            logger.warning("Zep client initialisation failed: %s", exc)
    else:
        app.state.zep_client = None
        logger.warning("ZEP_API_KEY not set — Zep client not initialised.")

    logger.info("Fortarisville API v%s started successfully.", APP_VERSION)
    yield
    logger.info("Fortarisville API shutting down.")


def create_app() -> FastAPI:
    import os
    from dotenv import load_dotenv

    load_dotenv()

    cors_origins_raw = os.getenv("CORS_ORIGINS", "http://localhost:3000")
    cors_origins = [origin.strip() for origin in cors_origins_raw.split(",")]

    application = FastAPI(
        title="Fortarisville API",
        version=APP_VERSION,
        description="Fortaris simulation platform backend",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(projects_router, prefix="/api/projects", tags=["projects"])
    application.include_router(simulations_router, prefix="/api/simulations", tags=["simulations"])
    application.include_router(reports_router, prefix="/api/reports", tags=["reports"])
    application.include_router(validate_router, prefix="/api/validate", tags=["validate"])
    application.include_router(suggest_router, prefix="/api/suggest-segments", tags=["wizard"])
    application.include_router(direct_simulate_router, prefix="/api/direct-simulate", tags=["wizard"])
    application.include_router(quickscan_router, prefix="/api/quickscan", tags=["quickscan"])
    application.include_router(cascade_router, prefix="/api/cascade", tags=["cascade"])
    application.include_router(benchmarks_router, prefix="/api/benchmarks", tags=["benchmarks"])

    @application.get("/api/templates", tags=["templates"])
    async def list_templates():
        """Return all available domain templates."""
        import json as _json
        templates_dir = Path(__file__).parent / "data" / "templates"
        templates = []
        if templates_dir.exists():
            for f in sorted(templates_dir.glob("*.json")):
                try:
                    with open(f, encoding="utf-8") as fh:
                        templates.append(_json.load(fh))
                except Exception:
                    pass
        return {"templates": templates}

    @application.get("/api/templates/{template_id}", tags=["templates"])
    async def get_template(template_id: str):
        """Return a specific domain template by ID."""
        import json as _json
        from fastapi import HTTPException as _HTTPException
        template_path = Path(__file__).parent / "data" / "templates" / f"{template_id}.json"
        if not template_path.exists():
            raise _HTTPException(status_code=404, detail=f"Template '{template_id}' not found.")
        with open(template_path, encoding="utf-8") as fh:
            return _json.load(fh)

    @application.get("/health", tags=["health"])
    async def health():
        import os
        env_vars_present = all(os.getenv(var) for var in REQUIRED_ENV_VARS)
        return {
            "status": "ok",
            "version": APP_VERSION,
            "models": {
                "agent": os.getenv("AGENT_MODEL", ""),
                "report": os.getenv("REPORT_MODEL", ""),
            },
            "env_vars_present": env_vars_present,
        }

    return application


app = create_app()
