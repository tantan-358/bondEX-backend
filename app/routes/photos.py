import mimetypes
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app import db

router = APIRouter(prefix="/photos", tags=["photos"])


def _uploads_dir() -> Path:
    # Keep uploads alongside the sqlite DB (under backend/app/.. => backend/data by default).
    base = Path("data")
    return base / "uploads" / "photos"


async def _ensure_order_exists(order_id: str) -> None:
    exists = await db.order_get(order_id)
    if exists is not None:
        return
    await db.order_upsert(
        order_id=order_id,
        status="waiting",
        destination={},
        delivery_date="",
        items=[],
        contact={},
        payment={},
        messages=[],
    )


@router.post("/upload")
async def upload_photo(
    file: UploadFile = File(...),
    order_id: str | None = Form(default=None),
    photo_type: str | None = Form(default=None),
    uploaded_by: str | None = Form(default=None),
) -> dict:
    if not file:
        raise HTTPException(status_code=400, detail="Missing file")

    # Guess extension from original filename or content-type; fallback to .bin.
    content_type = (file.content_type or "").lower()
    ext = Path(file.filename or "").suffix.lower()
    if not ext:
        ext_guess = mimetypes.guess_extension(content_type)
        ext = ext_guess or ".bin"
    if not ext.startswith("."):
        ext = f".{ext}"

    photo_id = f"{uuid.uuid4().hex}{ext}"
    dest_dir = _uploads_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / photo_id

    # Read full content (acceptable for small demo photos).
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    dest_path.write_bytes(content)

    if order_id and order_id.strip():
        try:
            oid = order_id.strip()
            await _ensure_order_exists(oid)
            await db.order_photo_insert(
                order_id=oid,
                photo_path=f"/api/photos/{photo_id}",
                mime_type=content_type or None,
                size_bytes=len(content),
                photo_type=(photo_type or "evidence").strip() or "evidence",
                uploaded_by=(uploaded_by or "").strip() or None,
            )
            await db.order_event_insert(
                oid,
                "photo_uploaded",
                actor_role="hotel_staff",
                payload={"photoId": photo_id, "photoType": (photo_type or "evidence")},
            )
        except Exception:
            # Do not fail upload when optional persistence fails.
            pass

    # Return a backend-relative URL; frontend will prefix with NEXT_PUBLIC_BACKEND_URL.
    return {"photoId": photo_id, "url": f"/api/photos/{photo_id}"}


@router.get("/{photo_id}")
async def get_photo(photo_id: str) -> FileResponse:
    # Basic safety: prevent path traversal by only allowing simple filenames.
    safe_name = Path(photo_id).name
    if safe_name != photo_id:
        raise HTTPException(status_code=400, detail="Invalid photo id")

    path = _uploads_dir() / safe_name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Photo not found")

    # Let FileResponse infer content-type from the file extension.
    return FileResponse(path)

