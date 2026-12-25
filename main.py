import os
import sqlite3
from contextlib import asynccontextmanager, closing
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Annotated, BinaryIO
from uuid import UUID, uuid4

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from PIL import Image, ImageOps

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("BIRDWATCHER_DATA_DIR", PROJECT_DIR / "data")).resolve()
DATABASE = DATA_DIR / "journal.sqlite3"
MEDIA_DIR = DATA_DIR / "photos"
MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_PHOTO_PIXELS = 24_000_000
PHOTO_FORMATS = ("JPEG", "PNG", "WEBP")

templates = Jinja2Templates(directory=PROJECT_DIR / "templates")


@asynccontextmanager
async def lifespan(app: FastAPI):
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE)) as db, db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS sightings (
                id TEXT PRIMARY KEY,
                species TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                photo_path TEXT NOT NULL UNIQUE
            )
            """
        )
    yield


app = FastAPI(title="Smart Birdwatcher", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=PROJECT_DIR / "static"), name="static")


def list_sightings() -> list[dict[str, str]]:
    with closing(sqlite3.connect(DATABASE)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            """
            SELECT id, species, observed_at, photo_path
            FROM sightings
            ORDER BY observed_at DESC, id DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def decode_photo(source: BinaryIO) -> Image.Image:
    contents = source.read(MAX_PHOTO_BYTES + 1)
    if len(contents) > MAX_PHOTO_BYTES:
        raise ValueError("Choose a photo that is 10 MB or smaller.")

    try:
        with Image.open(BytesIO(contents), formats=PHOTO_FORMATS) as image:
            if image.width * image.height > MAX_PHOTO_PIXELS:
                raise ValueError("Choose a photo that is 24 megapixels or smaller.")
            if getattr(image, "is_animated", False):
                raise ValueError("Choose a still photo.")
            photo = ImageOps.exif_transpose(image).convert("RGB")
            photo.info.clear()
            return photo
    except Image.DecompressionBombError as error:
        raise ValueError("Choose a photo that is 24 megapixels or smaller.") from error
    except (OSError, SyntaxError) as error:
        raise ValueError("Choose a readable JPEG, PNG, or WebP photo.") from error


def record_sighting(species: str, source: BinaryIO) -> None:
    species = species.strip()
    if not 1 <= len(species) <= 100:
        raise ValueError("Enter a species name between 1 and 100 characters.")

    sighting_id = uuid4()
    photo_path = MEDIA_DIR / f"{sighting_id}.jpg"
    pending_path = photo_path.with_suffix(".tmp")
    observed_at = datetime.now(UTC).isoformat(timespec="milliseconds")
    try:
        with decode_photo(source) as photo:
            photo.save(pending_path, format="JPEG", quality=90)
        pending_path.replace(photo_path)
        with closing(sqlite3.connect(DATABASE)) as db, db:
            db.execute(
                """
                INSERT INTO sightings (id, species, observed_at, photo_path)
                VALUES (?, ?, ?, ?)
                """,
                (str(sighting_id), species, observed_at, photo_path.relative_to(DATA_DIR).as_posix()),
            )
    except Exception:
        pending_path.unlink(missing_ok=True)
        photo_path.unlink(missing_ok=True)
        raise


@app.get("/", response_class=HTMLResponse)
def journal(request: Request):
    return templates.TemplateResponse(
        request,
        "journal.html",
        {"sightings": list_sightings(), "species": ""},
    )


@app.post("/sightings", response_class=HTMLResponse, status_code=303)
def add_sighting(
    request: Request,
    species: Annotated[str, Form()],
    photo: Annotated[UploadFile, File()],
):
    try:
        record_sighting(species, photo.file)
    except ValueError as error:
        return templates.TemplateResponse(
            request,
            "journal.html",
            {"sightings": list_sightings(), "error": str(error), "species": species[:100]},
            status_code=422,
        )
    return RedirectResponse(request.url_for("journal"), status_code=303)


@app.get("/api/sightings")
def sightings_api() -> list[dict[str, str]]:
    return [
        {
            "id": sighting["id"],
            "species": sighting["species"],
            "observed_at": sighting["observed_at"],
            "photo_url": f"/photos/{sighting['id']}",
        }
        for sighting in list_sightings()
    ]


@app.get("/photos/{sighting_id}", response_class=FileResponse)
def sighting_photo(sighting_id: UUID):
    with closing(sqlite3.connect(DATABASE)) as db:
        row = db.execute(
            "SELECT photo_path FROM sightings WHERE id = ?", (str(sighting_id),)
        ).fetchone()
    if row is None or not (DATA_DIR / row[0]).is_file():
        raise HTTPException(status_code=404, detail="Photo not found")
    return FileResponse(DATA_DIR / row[0], media_type="image/jpeg")
