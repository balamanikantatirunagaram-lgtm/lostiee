
from app.db.database import get_conn
from fastapi import APIRouter

router = APIRouter()


@router.get("/campuses")
def list_campuses():
    with get_conn() as conn:
        campuses = [dict(r) for r in conn.execute("SELECT * FROM campuses ORDER BY name").fetchall()]
        locs = [dict(r) for r in conn.execute("SELECT * FROM campus_locations ORDER BY name").fetchall()]
    return {"campuses": campuses, "locations": locs}
