import os
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

from pasteup import __version__
from pasteup.services.cover_collage import COVER_COLLAGE_TEMPLATE_OPTIONS
from pasteup.services.folder_opener import open_button_label
from pasteup.services.fonts import BUNDLED_FONTS, DEFAULT_TEXT_FONT, DEFAULT_TITLE_FONT
from pasteup.services.video_exporter import FFMPEG_MISSING, ffmpeg_install_advice, find_ffmpeg
from pasteup.static_files import static_url
from mullion import DEFAULT_DPI

# Prefills the input-folder field so a regular workflow does not need retyping on
# every launch. It is read from the environment rather than written here because
# any real value is somebody's home directory.
INPUT_FOLDER_ENV_VAR = "PASTEUP_INPUT_FOLDER"

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[1] / "templates")
# The page's script and style sheet by an address that changes with them, so an
# upgrade is never run with the last version's copy (see static_files.py).
templates.env.globals["static_url"] = static_url
# In the footer, so a page says which Pasteup served it: an old one still running
# keeps serving the old page after an upgrade.
templates.env.globals["pasteup_version"] = __version__


@router.get("/")
def index(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "request": request,
            "defaults": {
                "input_folder": os.environ.get(INPUT_FOLDER_ENV_VAR, ""),
                # app.js derives the output folder from the input folder on load.
                "output_folder": "",
                "page_width": 3000,
                "page_height": 3000,
                "gap": 30,
                "margin": 60,
                "format": "JPG",
                "page_unit": "px",
                "dpi": DEFAULT_DPI,
            },
            # "Open in Finder" and the like, or None where no folder can be
            # opened for this browser, which then shows no such buttons.
            "open_folder_label": open_button_label(request.client.host if request.client else None),
            # Looked for on each load, so installing ffmpeg needs only a reload.
            "video_unavailable": None if find_ffmpeg() else f"{FFMPEG_MISSING} {ffmpeg_install_advice()}, then reload this page.",
            # The page lists these at once, and adds the computer's own fonts once read.
            "bundled_fonts": [{"id": font.id, "name": font.name} for font in BUNDLED_FONTS],
            "default_title_font": DEFAULT_TITLE_FONT,
            "default_text_font": DEFAULT_TEXT_FONT,
            "cover_collage_templates": [
                {"value": value, "name": name, "label": label}
                for value, name, label in COVER_COLLAGE_TEMPLATE_OPTIONS
            ],
        },
    )
