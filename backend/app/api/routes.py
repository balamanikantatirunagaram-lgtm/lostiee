from app.api import (
    admin,
    auth,
    campuses,
    images,
    investigations,
    notifications,
    recovery,
    reports,
)
from fastapi import APIRouter

router = APIRouter(prefix="/api")
for module in (auth, campuses, images, reports, investigations, recovery, notifications, admin):
    router.include_router(module.router)
