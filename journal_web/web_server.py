import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from uuid import UUID
from zipfile import BadZipFile

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from journal_web.sighting_storage import (
    PHOTO_MEDIA_TYPES,
    decode_photo,
    find_photo,
    initialize_storage,
    list_sightings,
    read_photo,
    record_sighting,
)

APP_DIR = Path(__file__).resolve().parent
logger = logging.getLogger(__name__)
templates = Jinja2Templates(directory=APP_DIR / "templates")


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_storage()
    app.state.species_suggester = None
    try:
        from bird_inference.species_classifier import SpeciesSuggester

        app.state.species_suggester = SpeciesSuggester()
    except (ImportError, OSError, RuntimeError, ValueError, BadZipFile) as error:
        logger.warning("Species suggestions are unavailable: %s", error)
    try:
        yield
    finally:
        if app.state.species_suggester is not None:
            app.state.species_suggester.close()


app = FastAPI(title="Smart Birdwatcher", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")


@app.get("/", response_class=HTMLResponse)
def journal(request: Request):
    return templates.TemplateResponse(
        request,
        "sighting_journal.html",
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
            "sighting_journal.html",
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


@app.post("/api/suggest-species")
def suggest_species(request: Request, photo: Annotated[UploadFile, File()]) -> dict[str, list[str]]:
    suggester = request.app.state.species_suggester
    if suggester is None:
        raise HTTPException(status_code=503, detail="Species suggestions are unavailable. You can enter a species manually.")
    try:
        decoded, _ = decode_photo(read_photo(photo.file))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    try:
        with decoded:
            return {"suggestions": suggester.suggest(decoded)}
    except (OSError, RuntimeError, ValueError) as error:
        logger.exception("Photo classification failed")
        raise HTTPException(
            status_code=503,
            detail="Species suggestions are unavailable. You can enter a species manually.",
        ) from error


@app.get("/photos/{sighting_id}", response_class=FileResponse)
def sighting_photo(sighting_id: UUID):
    path = find_photo(sighting_id)
    if path is None:
        raise HTTPException(status_code=404, detail="Photo not found")
    return FileResponse(
        path,
        media_type=PHOTO_MEDIA_TYPES[path.suffix],
        headers={"X-Content-Type-Options": "nosniff"},
    )
