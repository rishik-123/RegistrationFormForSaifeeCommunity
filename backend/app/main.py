from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine, get_db
from app.models.membership import PortalSetting

DEFAULT_PORTAL_SETTINGS = [
    ("effective_date", "[TO_BE_CONFIGURED_EFFECTIVE_DATE]", "Membership effective date shown in guidelines email"),
    ("membership_fees", "[TO_BE_CONFIGURED_FEE_STRUCTURE]", "Official fee structure shown in guidelines email"),
    ("venue", "[TO_BE_CONFIGURED_LIBRARY_VENUE]", "Library venue address"),
    ("library_timings", "[TO_BE_CONFIGURED_LIBRARY_TIMINGS]", "Library operating hours"),
    ("contact_email", "[TO_BE_CONFIGURED_CONTACT_EMAIL]", "Official contact email"),
    ("contact_phone", "[TO_BE_CONFIGURED_CONTACT_PHONE]", "Official contact phone"),
    ("ijaamat_url", "[TO_BE_CONFIGURED_IJAAMAT_PORTAL_URL]", "Official iJamaat payment portal URL"),
]


def seed_default_settings() -> None:
    settings = get_settings()
    env_overrides = {
        "effective_date": settings.PORTAL_EFFECTIVE_DATE,
        "membership_fees": settings.PORTAL_MEMBERSHIP_FEES,
        "venue": settings.PORTAL_VENUE,
        "library_timings": settings.PORTAL_LIBRARY_TIMINGS,
        "contact_email": settings.PORTAL_CONTACT_EMAIL,
        "contact_phone": settings.PORTAL_CONTACT_PHONE,
        "ijaamat_url": settings.PORTAL_IJAAMAT_URL,
    }
    db = SessionLocal()
    try:
        for key, default_val, desc in DEFAULT_PORTAL_SETTINGS:
            existing = db.query(PortalSetting).filter(PortalSetting.key == key).first()
            if not existing:
                db.add(
                    PortalSetting(
                        key=key,
                        value=env_overrides.get(key, default_val),
                        description=desc,
                    )
                )
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_default_settings()
    yield


settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Membership enrollment, status tracking, and payment receipt submission portal for Maktabat Hamidiyah – Marol.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": settings.APP_NAME}


@app.get("/api/v1/health/ready", tags=["Health"])
def readiness_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected", "service": settings.APP_NAME}
