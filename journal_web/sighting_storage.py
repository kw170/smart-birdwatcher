import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import BinaryIO
from uuid import UUID, uuid4

from PIL import Image, ImageOps

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA_DIR = Path(os.environ.get("BIRDWATCHER_DATA_DIR", DEFAULT_DATA_DIR)).resolve()
DATABASE = DATA_DIR / "journal.sqlite3"
MEDIA_DIR = DATA_DIR / "photos"
MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_PHOTO_PIXELS = 24_000_000
PHOTO_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
PHOTO_MEDIA_TYPES = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def initialize_storage() -> None:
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


def read_photo(source: BinaryIO) -> bytes:
    contents = source.read(MAX_PHOTO_BYTES + 1)
    if len(contents) > MAX_PHOTO_BYTES:
        raise ValueError("Choose a photo that is 10 MB or smaller.")
    return contents


def decode_photo(contents: bytes) -> tuple[Image.Image, str]:
    try:
        with Image.open(BytesIO(contents), formats=tuple(PHOTO_FORMATS)) as image:
            if image.width * image.height > MAX_PHOTO_PIXELS:
                raise ValueError("Choose a photo that is 24 megapixels or smaller.")
            if getattr(image, "is_animated", False):
                raise ValueError("Choose a still photo.")
            return ImageOps.exif_transpose(image).convert("RGB"), PHOTO_FORMATS[image.format]
    except Image.DecompressionBombError as error:
        raise ValueError("Choose a photo that is 24 megapixels or smaller.") from error
    except (OSError, SyntaxError) as error:
        raise ValueError("Choose a readable JPEG, PNG, or WebP photo.") from error


def record_sighting(species: str, source: BinaryIO) -> None:
    species = species.strip()
    if not 1 <= len(species) <= 100:
        raise ValueError("Enter a species name between 1 and 100 characters.")

    contents = read_photo(source)
    decoded, extension = decode_photo(contents)
    decoded.close()
    sighting_id = uuid4()
    photo_path = MEDIA_DIR / f"{sighting_id}{extension}"
    pending_path = photo_path.with_suffix(".tmp")
    observed_at = datetime.now(UTC).isoformat(timespec="milliseconds")
    try:
        pending_path.write_bytes(contents)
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


def find_photo(sighting_id: UUID) -> Path | None:
    with closing(sqlite3.connect(DATABASE)) as db:
        row = db.execute(
            "SELECT photo_path FROM sightings WHERE id = ?", (str(sighting_id),)
        ).fetchone()
    if row is None:
        return None
    path = DATA_DIR / row[0]
    return path if path.suffix in PHOTO_MEDIA_TYPES and path.is_file() else None
