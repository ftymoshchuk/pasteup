# Pasteup

Turn a folder of clip art into listing images: preview sheets, a cover collage
and a short preview video, ready for Etsy and other marketplaces. And into the
product itself, for printables: print-ready PDFs for US Letter and A4. Pasteup runs
on your own computer and works in your browser.

The name comes from *paste-up*, how clip art was used before desktop
publishing: cut out by hand and pasted onto a layout board.

## What it does
- **Preview sheets:** every image on white pages, as PNG or JPG at a chosen
  DPI: as a **showcase**, side by side in rows that fill each sheet, or in a
  4x3 grid.
- **Cover collage:** a single page in one of three layouts, for a listing's
  main image, with a title panel over its centre: the bundle's title (its
  folder's name without its number), its count, a subtitle and a small line,
  each one editable. Pick the fonts from Pasteup's own and every font
  installed on your computer; a preview shows the cover before it's saved, and
  **Shuffle** picks other images.
- **Watermark:** your shop's name, or any short text, in the bottom right
  corner of every preview sheet and cover, so they're marked as yours. The
  page remembers it.
- **Preview video:** an MP4 slideshow of the sheets, exactly as long as you ask
  (Etsy's listing videos run 5 to 15 s).
- **Resize or change format:** every image made 2x, 3x or 4x bigger, or kept
  at its size in another format, such as a JPG of each PNG, or set to 300 DPI
  with its pixels untouched. Straight after picking the folder, with no sheets
  needed. The folder check and the result show each size in pixels, inches
  and centimetres, and the DPI the files carry. Saved in a `PNG` and a `JPG`
  folder, or only one: the PNG keeps any transparency, the JPG is on white.
- **Print sheets (PDF):** for junk journal kits, ephemera and other printables,
  a PDF for US Letter and one for A4 with every image at its real size, ready
  to print and cut out: its pixels at the DPI saved in it, or at one DPI for
  every image. Pages are filled to waste as little paper as possible, each
  row of images sharing a top edge to cut along, with optional cut lines and a
  note asking buyers to print at 100%. An image too big for the paper is
  turned to fit, or else shrunk, and the result says which.
- **Clean-up:** transparent PNGs land on white instead of black, phone photos
  are turned upright, and near-white backgrounds can be removed.
- **Batch mode:** process every bundle folder under a parent folder in one go.
- **Your folders:** a bundle can keep its images loose or in format folders
  such as `PNG Files` and `JPG Files`, and results can be saved anywhere. Pick
  them in your computer's own folder window, which opens when you click the
  folder's field or **Browse…**, or type or paste their paths, and open the
  results in Finder or File Explorer from the page.

## Install
You need Python 3.11 or newer. Preview videos also need
[ffmpeg](https://ffmpeg.org/download.html); everything else works without it.

On Linux, **Browse…** uses your desktop's folder window through `zenity` or
`kdialog`, which most desktops have; without either, it opens Pasteup's own
folder browser instead.

Install Pasteup as a command of its own with [pipx](https://pipx.pypa.io) or
[uv](https://docs.astral.sh/uv/), with no virtualenv to manage:

```bash
pipx install pasteup
# or
uv tool install pasteup
```

To update it later: `pipx upgrade pasteup` or `uv tool upgrade pasteup`, then
restart Pasteup. The page shows the version you run and says when a newer one
is out (**Update check**, under Run, says how it asks). To try
it without installing anything: `uvx pasteup`.

For changes not released yet, install from GitHub instead:
`pipx install git+https://github.com/ftymoshchuk/pasteup.git`.

### No pipx yet?
Install pipx once (or uv, which needs nothing else), then open a new terminal
window so the command is found:

- **macOS:** `brew install pipx`, then `pipx ensurepath`. Without
  [Homebrew](https://brew.sh), install uv instead:
  `curl -LsSf https://astral.sh/uv/install.sh | sh`
- **Windows:** `py -m pip install --user pipx`, then `py -m pipx ensurepath`.
  Or install uv from PowerShell:
  `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
- **Linux:** `sudo apt install pipx` (Debian, Ubuntu) or `sudo dnf install pipx`
  (Fedora), then `pipx ensurepath`.

Then run `pipx install pasteup`, or `uv tool install pasteup` if you chose uv.

## Run
```bash
pasteup
```
Pasteup starts and opens in your browser. Keep its window open while you use
it, and press Ctrl+C there to stop it. Running `pasteup` again while it runs
just opens it again, and if another program has port 8000, Pasteup takes the
next free port and says which.

**To start it with a double-click,** run `pasteup --shortcut` once. It puts a
launcher on your desktop (`Pasteup.command` on macOS, `Pasteup.bat` on
Windows) or in your applications menu on Linux. Run it again if you reinstall
Pasteup somewhere else.

`pasteup --help` lists the options, among them `--no-browser` and `--port`;
`python -m pasteup` works too. The API docs are at `/docs`.

Pasteup reads and writes files at the paths you give it and has no login, so
keep it on `127.0.0.1` (the default). See [SECURITY.md](https://github.com/ftymoshchuk/pasteup/blob/main/SECURITY.md).

### Update check
Under its title the page shows the version running and, when it can tell,
whether a newer release is on PyPI. To know, the app asks PyPI for the
package's public release list, with no folder, file name or image in the
request, when the page loads and at most once every six hours. Offline, or with
`PASTEUP_NO_UPDATE_CHECK` set, the page shows the version and nothing more.

### Optional environment variables
- `PASTEUP_INPUT_FOLDER`: prefills the input-folder field, e.g.
  `PASTEUP_INPUT_FOLDER=~/Pictures/clip-art pasteup`.
- `PASTEUP_ALLOWED_HOSTS`: comma-separated host names to accept besides
  `localhost`, `127.0.0.1` and `[::1]`. Only for serving the app under another
  name on purpose.
- `PASTEUP_NO_UPDATE_CHECK`: set to anything (e.g. `1`) so the page never asks
  PyPI whether a newer Pasteup is out. See **Update check** below.

## Development
```bash
git clone https://github.com/ftymoshchuk/pasteup.git
cd pasteup
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
ruff check .
pytest
```
CI runs the same on Python 3.11, 3.12 and 3.13, against a regular install of
the package and with ffmpeg present, so the preview-video tests encode real
files. It also builds the package, checks the README renders on PyPI and
installs the wheel. Its `ci-passed` job succeeds only when every other job
does, and is the one check `main` requires.

Every action the workflows use is pinned to a commit, and the dependencies in
`pyproject.toml` are pinned with `~=`. Once a week Dependabot proposes moving
those pins, each as a pull request that has to pass `ci-passed` like any other
(`.github/dependabot.yml`).

`scripts/protect-repo.sh` applies the repository's branch ruleset and security
settings through the GitHub CLI; it needs `gh` signed in as a repository admin.

### Releasing
1. Bump `__version__` in `src/pasteup/__init__.py` and move the
   `[Unreleased]` entries in `CHANGELOG.md` under a heading for that version.
2. Merge that through a pull request.
3. Tag the merge commit and push the tag, e.g.
   `git tag v0.6.0 origin/main && git push origin v0.6.0`.

The `Release` workflow then builds the package, refuses a tag that does not
match the built version or a changelog that does not name it, runs the test
suite against the built wheel, publishes to PyPI by trusted publishing (no
token is stored anywhere), and installs the result back from PyPI to check it.
PyPI trusts `release.yml` running in this repository's `pypi` environment.

Project layout:
- `src/pasteup/main.py`: the FastAPI app
- `src/pasteup/routes/`: the page and the `/api/jobs` endpoints
- `src/pasteup/services/`: scanning and browsing folders, page composition,
  collages, print sheets and the PDF writer, export, video
- `src/pasteup/models/`: request and response schemas
- `src/pasteup/templates/` and `src/pasteup/static/`: the UI
- `src/pasteup/cli.py`: the `pasteup` command; `shortcut.py` makes its launchers
- `tests/`

---

## Expected Supported File Types
Input scan supports the following image extensions (case-insensitive):
- `.jpg`
- `.jpeg`
- `.png`
- `.webp`

Notes:
- A scan reads the images directly inside the folder. A bundle without any
  that keeps them in **format folders** instead is read from those: a folder
  named for a format, such as `PNG Files`, `PNG`, `PNGs`, `JPG Files`, `JPEG`
  or `jpg images`, in any case. Sheets and covers use one of them, PNG when
  there is one, so each item shows once; upscaling copies all of them.
- Hidden files, whose names start with a dot, are skipped. Most are the `._`
  files a Mac writes beside the files it copies to an exFAT or FAT32 drive or
  to some network shares: they carry the image's extension but hold no image.
- Hidden folders, `__MACOSX` (left by unpacking a zip made on a Mac) and
  `---Created---` are never offered as bundles, and covers don't look inside
  them.
- Export output format supports `PNG` and `JPG`; print sheets are PDFs.

---

## Default Setting Values
Default UI values:
- input folder: empty (set `PASTEUP_INPUT_FOLDER` to prefill it)
- `page_width`: `3000`
- `page_height`: `3000`
- `gap`: `30`
- `margin`: `60`
- `format`: `JPG`
- `page_unit`: `px` (also accepts `in` and `mm`, converted at `dpi`)
- `dpi`: `300`
- `background_clean_mode`: `off` (`flatten` or `transparent` to enable)
- `background_tolerance`: `240`
- `background_feather`: `1`
- `watermark`: empty (none); the page remembers the last one typed
- `include_partial_page`: `false`
- sheet `layout`: `showcase` in the app; `grid` for API requests that leave it
  out, as before
- `images_per_page`: `12` (showcase only)
- resizing `scale`: `2` (also `1` for the same size, `3` or `4`)
- resizing `save_as`: `both` (PNG and JPG; also `png` or `jpg`)
- print sheets `papers`: `["letter", "a4"]`; `dpi`: `null` (each file's own,
  300 for a file with none); `margin`: `0.25` in (`6` mm); `gap`: `0.125` in
  (`3` mm); `cut_lines`: `false`; `print_note`: `true`

Behavior defaults:
- Scan sample size: first `5` files (`sample_files`) in sorted order.
- Images per page: `12` in the grid (4x3); in a showcase, at most
  `images_per_page`, shared evenly over the fewest sheets that hold them.
- Export naming: `page_001`, `page_002`, ...
- Export conflict handling: never overwrite existing `page_###`; continue at next index.
- Print sheets: `print_sheets_letter.pdf` and `print_sheets_a4.pdf`; a PDF
  already there is never overwritten, the new one is `print_sheets_letter_2.pdf`
  and so on.
- Upscaled images keep their image's name, in `PNG` and `JPG` folders inside
  the bundle's output folder, so upscaling again replaces the files the last
  run made.
- Output folder: a `---Created---` folder next to the folder scanned, unless
  another is chosen in **Saves to**. The page remembers that choice for the
  folder scanned.
- Listing images (preview sheets, covers and print sheets) go in **Saves to**
  too, unless another folder is chosen in step 3's **Listing images go to**,
  also remembered for the folder scanned.

---

## Endpoint Descriptions
Base URL: `http://127.0.0.1:8000`

### `GET /api/jobs/health`
Health check endpoint.

**Response**
```json
{"status": "ok", "app": "pasteup", "version": "0.6.0"}
```

### `GET /api/jobs/version`
Whether a newer Pasteup is out, as the page shows it under the title. The
newest release is asked of PyPI (the only request Pasteup makes to the
internet; it sends nothing about you or your files), at most once every six
hours, and `status` is `"unknown"` with an empty `message` when it can't be
asked, when `PASTEUP_NO_UPDATE_CHECK` is set, or for a pre-release or
development build.

**Response**
```json
{"current": "0.5.0", "latest": "0.6.0", "status": "outdated",
 "message": "Pasteup 0.6.0 is out. Run: pipx upgrade pasteup (or: uv tool upgrade pasteup), then restart Pasteup."}
```
`status` is `"latest"`, `"outdated"` or `"unknown"`.

### `POST /api/jobs/scan-folder`
Validates a folder and scans for supported image files.

**Request body**
```json
{
  "folder_path": "/path/to/images",
  "output_folder_path": "/path/to/images/-Done-"
}
```
- `output_folder_path` (str, optional): where results will be saved. When it
  is a folder inside `folder_path`, such as a `-Done-` folder, it is left out
  of `available_subfolders`: it is no bundle.

**Response fields**
- `valid` (bool): whether folder is usable and contains supported images.
- `image_count` (int): number of supported files found: those directly inside,
  or else those of the bundle's PNG folder, or else its JPG folder.
- `image_folders` (list[str]): the format folders the images were found in,
  such as `["PNG Files"]`; empty when they are loose in the folder.
- `sample_files` (list[str]): up to 5 sorted sample filenames.
- `estimated_pages` (int): `image_count // 12` (whole pages only).
- `available_subfolders` (list): when the folder has no images of its own, the
  folders inside it, each with `display_name` and `full_path`, for picking one
  bundle or listing many. Hidden folders, `__MACOSX` and `---Created---` are
  left out. Empty when the folder has images.
- `image_sizes` (object or null): the images' sizes and DPI, read from their
  files: `files`, `smallest` and `largest` (each `width`, `height` and `dpi`,
  which is null for a file that carries none), and `dpi`, how many files carry
  each DPI, as a list of `dpi` and `files`, the most common first.
- `suggested_title` (str or null): a cover's title from the folder's name,
  without its number (`01. Watercolor Flowers` gives `Watercolor Flowers`).
- `suggested_count` (str or null): a cover's count line, as `40 Clipart`.
- `message` (str): summary or error detail.

### `POST /api/jobs/pick-folder`
Opens the computer's own folder window, and answers once it closes, with the
folder chosen in it. **Browse…** uses it. A page can't read the path of a
folder picked with the browser's own file chooser, but Pasteup runs on the same
computer as the browser, so it shows the window itself: Finder's on macOS
(through `osascript`), File Explorer's on Windows (through Tk, part of most
Python installs), and on Linux the desktop's own through `zenity`, or
`kdialog` on KDE.

**Request body**
```json
{
  "start_path": "~/Pictures/clip-art",
  "title": "Choose the bundle folder"
}
```
- `start_path` (str, optional): where the window opens: that folder, or the
  nearest one above it that exists, as a **Saves to** folder may not be made
  yet. Blank opens the home folder.
- `title` (str, optional, at most 200 characters): the window's title.

**Response fields**
- `status` (str): `chosen`, with the folder in `path`; `cancelled` when the
  window was closed without a choice; `busy` when a window is open already
  (one at a time); or `unavailable` when none can be shown, as on a computer
  without a desktop, or for a browser on another computer, where the window
  would open on the wrong screen. The page then opens its own folder browser
  (`browse-folder`).
- `path` (str): the folder chosen; empty unless `status` is `chosen`.
- `message` (str): why no folder was chosen, when there is more to say.

A window left open for 4 minutes is closed, as `cancelled`, before the browser
stops waiting for the answer.

### `POST /api/jobs/open-folder`
Shows a folder in the computer's file manager: Finder on macOS, File Explorer
on Windows, and on Linux the desktop's own, through `xdg-open`. Behind
**Open in Finder** beside **Saves to**, and **Open** in **Your files**.

**Request body**
```json
{
  "folder_path": "/path/to/output"
}
```

**Response fields**
- `status` (str): `opened`; `missing` when there is no folder there, as before
  the first images are saved in it, or the path is a file; or `unavailable`
  when no file manager can be opened, as for a browser on another computer.
  The page shows the button only where one can be.
- `message` (str): why it wasn't opened.

Only folders are opened, never files, which would start the program they
belong to. On macOS, where an app is a folder too, a folder whose name has a
suffix, such as `Calculator.app`, is shown selected in Finder, not opened.

### `POST /api/jobs/browse-folder`
Lists the folders inside a folder, for Pasteup's own folder browser, which
**Browse…** opens where the computer's own folder window can't be shown
(`pick-folder` answers `unavailable`).

**Request body**
```json
{
  "folder_path": "~/Pictures"
}
```
A blank `folder_path` lists the home folder.

**Response fields**
- `path` (str): the folder listed. One that does not exist or cannot be opened
  gives way to the nearest folder above it that can, and `message` says why.
- `parent_path` (str | null): the folder above it; `null` at the top of a drive.
- `breadcrumbs` (list): `name` and `path` of each folder from the top of the
  drive down to this one.
- `folders` (list): `name` and `path` of each folder inside, sorted, leaving
  out hidden folders, `__MACOSX` and `---Created---`.
- `image_count` (int): supported images directly inside, counted as
  `scan-folder` counts them.
- `places` (list): shortcuts: the home folder, its Desktop, Documents,
  Downloads and Pictures folders when it has them, and each drive on Windows.
- `message` (str): empty unless a different folder was listed than the one
  asked for.
- `missing` (bool): `true` when the folder asked for doesn't exist, rather than
  couldn't be opened. The page says nothing then when browsing for **Saves
  to**, which often names a folder that isn't made yet.

### `POST /api/jobs/scan-selected-batch-folders`
Validates selected batch subfolders under a scanned parent folder and reports which selected folders are ready for generation.

**Request body**
```json
{
  "parent_folder_path": "/path/to/parent-folder",
  "selected_subfolders": ["/path/to/parent-folder/bundle-a", "/path/to/parent-folder/bundle-b"]
}
```

**Response fields**
- `parent_folder_path` (str): normalized parent folder path.
- `selected_folders` (int): selected subfolders submitted for validation.
- `valid_selected_folders` (int): selected subfolders with eligible top-level images.
- `invalid_selected_folders` (int): selected subfolders skipped because they are invalid or not ready.
- `scanned_folders` (list): per-folder scan summaries for valid selected folders, including image counts and samples.
- `skipped_folders` (list): per-folder scan summaries for selected folders that were skipped or invalid.
- `message` (str): validation summary.

### `POST /api/jobs/generate`
Used by the UI in **One bundle** mode. Scans one folder, composes its images
into pages in the chosen layout, and exports them.

**Request body**
```json
{
  "folder_path": "/path/to/images",
  "output_path": "/path/to/output",
  "page_width": 3000,
  "page_height": 4000,
  "gap": 30,
  "margin": 60,
  "format": "PNG",
  "page_unit": "px",
  "dpi": 300,
  "background_clean_mode": "off",
  "background_tolerance": 240,
  "background_feather": 1,
  "include_partial_page": false,
  "layout": "showcase",
  "images_per_page": 12
}
```

**Layout fields** (`/generate` and `/generate-all-folders`)
- `layout` (`grid` | `showcase`, default `grid`):
  - `grid`: twelve images a page, each centred in a cell of a 4x3 grid.
  - `showcase`: every image, trimmed to its content (a cutout to what it
    shows, an image on white to what isn't near-white), laid out in rows that
    span the page's width, or in columns where pieces stack better, as a
    masonry wall. The arrangement is the one that covers most of the page with
    rows of even height and no piece dwarfed by the rest; images may be
    reordered within a page for it, and the same images always get the same
    sheet. Nothing is cropped or overlaps, and room left over is spread between
    the images before it goes round the edges.
- `images_per_page` (int, 1-30, default `12`; showcase only): the most images a
  sheet holds. Images are shared evenly over the fewest sheets that hold them:
  14 make two sheets of 7, not 12 and 2. Every image is placed, so
  `include_partial_page` doesn't apply and `images_dropped` is `0`.

**Output quality fields** (shared by `/generate`, `/generate-all-folders`,
`/generate-cover-collage` and `/generate-cover-collage-batch`)
- `page_unit` (`px` | `in` | `mm`): unit for `page_width`/`page_height`. Anything
  other than `px` is converted to pixels at `dpi`, so `10 x 8 in` at `300` becomes
  `3000 x 2400 px`.
- `dpi` (int, 1-1200, default `300`): stamped into the exported file. Without it a
  `3000x4000` page carries no resolution and print software reads it at 72 DPI —
  41.7 x 55.6 in instead of 10 x 13.3 in.
- `background_clean_mode` (`off` | `flatten` | `transparent`, default `off`):
  cleans a near-white background off each image before it is placed. Only pixels
  **connected to the image border** are affected, so a white highlight inside the
  subject is left alone.
- `background_tolerance` (int, 0-255, default `240`): the lowest channel value
  counted as background. Lower catches more; too low starts eating the subject.
- `background_feather` (int, 0-25, default `1`): softens the mask edge, removing
  the grey halo around anti-aliased cut-outs.
- `watermark` (str, at most 100 characters, default empty): text put in the
  bottom right corner of every sheet and cover, such as the shop's name. Dark
  type over a pale halo, sized against the page's shorter side, so it reads on
  a white sheet and on a busy cover, and a cover preview shows it as the saved
  cover will. Empty, or only spaces, for none. Print sheets are never marked.
- `include_partial_page` (bool, default `false`, grid endpoints only): render a
  final page even when it is not completely filled.
- Pages are capped at 100 megapixels after unit conversion (a 24 x 36 in poster
  at 300 DPI is 78 MP); a larger request is refused with a message saying so.

**Preview video fields** (`/generate` and `/generate-all-folders`)
- `create_video` (bool, default `false`; alias `create_preview_video`): also
  write an MP4 slideshow of the generated pages.
- `video_duration_seconds` (number, over 0 and at most `120`, default `15`;
  alias `duration_seconds`): the video runs exactly this long. Etsy's listing
  videos max out at 15 s.
- `video_transition` (`none` | `crossfade` | `flip`, default `none`; alias
  `transition`): transitions last 0.5 s, less when pages are short.
- `video_filename` (default `preview.mp4`): a plain `.mp4` file name, written
  into the output folder. Paths are refused.

The video is encoded at 30 fps and scaled to at most 1920 px on its long side
(never scaled up). If ffmpeg is missing or fails, the pages are still exported
and the response message gives ffmpeg's error.

**Response fields**
- `success` (bool)
- `total_images` (int): images actually placed
- `pages_generated` (int)
- `output_files` (list[str]): generated file paths
- `output_path` (str): normalized output folder path
- `images_dropped` (int): trailing images left out because they did not fill a page
- `images_skipped` (int): files that could not be read as images
- `backgrounds_cleaned` (int): images whose background was cleaned
- `page_geometry` (str): resolved page size, e.g. `3000x2400px (10.00x8.00in at 300 DPI)`
- `video_file` (str | null), `video_created` (bool): the preview video, when requested
- `message` (str): generation summary

### `POST /api/jobs/generate-all-folders`
Used by the UI in **Many bundles** mode. Iterates bundle folders under a parent folder and writes each folder's generated pages under a created output root.

**Request body**
```json
{
  "parent_folder_path": "/path/to/parent-folder",
  "created_output_root_path": "/path/to/created-output-root",
  "page_width": 3000,
  "page_height": 4000,
  "gap": 30,
  "margin": 60,
  "format": "PNG",
  "selected_subfolders": ["/path/to/parent-folder/bundle-a", "/path/to/parent-folder/bundle-b"]
}
```

**Response fields**
- `success` (bool)
- `created_output_root_path` (str): normalized created output root
- `processed_folders` (int): selected bundle folders processed (kept for compatibility)
- `selected_folders` (int): selected bundle folders requested for generation
- `total_detected_folders` (int): eligible child folders detected under the parent folder
- `generated_folders` (int): bundle folders that produced pages
- `bundle_results` (list): per-folder generation summaries
- `message` (str): batch generation summary

### `POST /api/jobs/generate-cover-collage`
Makes one cover image for a folder: its images arranged in one of three layouts.

**Request body**
```json
{
  "folder_path": "/path/to/images",
  "output_path": "/path/to/output",
  "page_width": 3000,
  "page_height": 3000,
  "format": "JPG",
  "collage_template": "randomized-grid",
  "selected_cover_images": ["cover001.jpg", "cover002.png"],
  "cover_title": {
    "title": "Watercolor Flowers",
    "count": "40 Clipart",
    "subtitle": "Clipart Bundle",
    "licence": "Commercial License",
    "title_font": "bundled:caveat-bold",
    "text_font": "bundled:patrick-hand"
  },
  "seed": 1802147930
}
```
- `collage_template` (`randomized-grid` | `feature-spread` | `center-stage`,
  default `randomized-grid`): the layout.
- `cover_title` (object, optional): a title panel over the cover's centre;
  without it, the cover has no text. Every field is optional. A null or absent
  `title` is the folder's name without its number, and a null `count` is its
  number of images, as `40 Clipart`; `subtitle` and `licence` default to
  `Clipart Bundle` and `Commercial License`. An empty line is left out. The
  fonts are ids from `GET /api/jobs/fonts`; one no longer on the computer is
  refused.
- `seed` (int, optional): chooses the cover's images. The same seed makes the
  same cover; without one, a new cover is made each time.
- `image_fit` (`cover` | `contain`, default `cover`): `cover` fills each tile
  and crops the overflow; `contain` fits the whole image and leaves margins.
- `selected_cover_images` (list of file names, optional): use only these files.
  Names must match exactly, extension included; when none of them match, the
  request fails and says so.
- The output quality fields above apply too.

**Response fields**
- `success` (bool)
- `total_images` (int): images in the collage
- `pages_generated` (int)
- `output_files` (list[str]): the cover's file path
- `output_path` (str)
- `page_geometry` (str): resolved page size
- `seed` (int): the seed it was made with, to make it again
- `message` (str)

### `POST /api/jobs/preview-cover-collage`
The cover `/generate-cover-collage` would save for the same request, drawn with
its longest side 900 px, without saving anything. Send its `seed` with the save
request to save exactly the cover previewed.

**Response fields**
- `image` (str): the cover as a `data:image/jpeg;base64,...` URL
- `width`, `height` (int)
- `seed` (int)
- `total_images` (int), `message` (str)

### `GET /api/jobs/fonts`
The fonts a cover's title can use: Pasteup's own two (Caveat Bold and Patrick
Hand, under the SIL Open Font License), then every font installed on the
computer, by family and style.

**Response fields**
- `fonts` (list): each with `id`, `name` and `source` (`bundled` or
  `installed`)
- `default_title_font`, `default_text_font` (str): font ids

### `POST /api/jobs/generate-cover-collage-batch`
Makes one cover per bundle folder, as `/generate-all-folders` does for sheets.

**Request body**
```json
{
  "parent_folder_path": "/path/to/parent-folder",
  "created_output_root_path": "/path/to/created-output-root",
  "selected_subfolders": ["/path/to/parent-folder/bundle-a", "/path/to/parent-folder/bundle-b"],
  "page_width": 3000,
  "page_height": 3000,
  "format": "JPG",
  "collage_template": "feature-spread"
}
```
`collage_template`, `image_fit`, `cover_title`, `seed` and the output quality
fields work as for `/generate-cover-collage`. A null `title` or `count` is each
bundle's own.

**Response fields**
- `success` (bool)
- `created_output_root_path` (str)
- `processed_folders`, `selected_folders`, `total_detected_folders`,
  `generated_folders` (int): as for `/generate-all-folders`
- `bundle_results` (list): per bundle, `folder_name`, `success`,
  `pages_generated`, `total_images`, `output_path`, `output_files` and `message`
- `message` (str)

### `POST /api/jobs/upscale-images`
Makes every image of a bundle bigger, or keeps its size and changes only its
format, into a `PNG` and a `JPG` folder inside `output_path`, or only one of
them: `PNG/<name>.png` and `JPG/<name>.jpg`. The PNG keeps any transparency; a
JPG is on white. Images are resampled with Lanczos, which keeps edges smooth
but adds no detail.

- **Images loose in the bundle:** each saved as both a PNG and a JPG, the JPG
  flattened onto white, or only in the format `save_as` names.
- **A bundle with format folders**, such as `PNG Files` and `JPG Files`: with
  `save_as` `both`, copied folder by folder, each image in its own format. The
  PNG folder's images go to `PNG`, the JPG folder's to `JPG`. A bundle with
  only a PNG folder gets only PNGs. With `png` or `jpg`, the images come from
  the folder of that format, or from the other when there is none.

**Request body**
```json
{
  "folder_path": "/path/to/images",
  "output_path": "/path/to/output",
  "scale": 2,
  "save_as": "both",
  "dpi": 300
}
```
- `scale` (`1` | `2` | `3` | `4`, default `2`): how many times bigger each side
  becomes. `1` keeps the size, to change only the format: an image already in
  a format it is saved in is then copied as it is, rather than saved again.
- `save_as` (`both` | `png` | `jpg`, default `both`): the formats to save.
- `dpi` (int, 1-1200, or null; default `300`): written into every file. An
  image copied as it is keeps its pixels exactly: only the DPI written in it
  changes. Null keeps each file's own.
- Each file keeps its image's name, so upscaling again replaces what the last
  run made.
- Loose files sharing a name in different formats, such as `art.png` and
  `art.jpg`, would be saved over each other, so one gives both formats: PNG
  first, then WebP, then JPG.
- Upscaled images are capped at 100 megapixels; an image that would pass that
  is left out and named in the response.

**Response fields**
- `success` (bool): whether any image was saved
- `scale` (int), `save_as` (str): as asked
- `total_images` (int): images saved
- `own_format` (bool): `true` when the bundle has format folders, so each image
  was saved only in its own format
- `output_path` (str): the output folder
- `png_folder`, `jpg_folder` (str): the two folders inside it; blank for a
  format with nothing saved
- `output_files` (list[str]): every file written
- `images_skipped` (int): files that could not be read as images
- `too_large_files` (list[str]): images left out for passing the cap
- `same_name_files` (list[str]): files left out for sharing a name with the
  image that was used
- `dpi` (int or null): as asked
- `image_sizes` (object or null): the saved files' sizes and DPI, read back
  from them, as for `scan-folder`
- `message` (str)

### `POST /api/jobs/upscale-images-batch`
Upscales or changes the format of each selected bundle, into
`<created_output_root_path>/<bundle>/PNG` and `/JPG`. It takes `scale` and
`save_as` as `upscale-images` does. The output root can sit inside the parent folder, as a `-Done-`
folder does: it is never taken for a bundle.

**Request body**
```json
{
  "parent_folder_path": "/path/to/parent-folder",
  "created_output_root_path": "/path/to/created-output-root",
  "selected_subfolders": ["/path/to/parent-folder/bundle-a", "/path/to/parent-folder/bundle-b"],
  "scale": 4,
  "save_as": "both",
  "dpi": 300
}
```

**Response fields**
- `success` (bool)
- `created_output_root_path` (str)
- `processed_folders`, `selected_folders`, `total_detected_folders`,
  `generated_folders` (int): as for `/generate-all-folders`
- `scale` (int)
- `bundle_results` (list): per bundle, `folder_name`, `success`,
  `total_images`, `output_path`, `images_skipped`, `too_large_files`,
  `same_name_files`, `image_sizes` and `message`
- `dpi` (int or null), `image_sizes` (object or null): as for one bundle, for
  every bundle's files together
- `message` (str)

### `POST /api/jobs/print-sheets`
A printable PDF per paper size of one bundle's images, each at its real size,
for junk journal kits, ephemera and other printables. The images are those the
folder check counts. Each prints at its pixels over its DPI: the DPI saved in
the file (300 for a file that carries none), or `dpi` for every image. An
image too big for the paper is turned a quarter turn if that makes it fit, and
otherwise shrunk as little as fits. Fully transparent edges are trimmed, as
they print as nothing; white edges are kept, as they may be the card itself,
unless background clean-up makes them transparent. Images are embedded as
JPEG on white, no sharper than 300 DPI (or their own DPI, when higher) at the
size they print. The PDF asks print dialogs to print at actual size.

**Request body**
```json
{
  "folder_path": "/path/to/bundle",
  "output_path": "/path/to/output",
  "papers": ["letter", "a4"],
  "dpi": null,
  "unit": "in",
  "margin": 0.25,
  "gap": 0.125,
  "cut_lines": false,
  "print_note": true,
  "background_clean_mode": "off"
}
```
- `papers` (list): `"letter"` (8.5 x 11 in) and/or `"a4"` (210 x 297 mm).
- `dpi` (int 1-1200 or null): print every image at this DPI; null for each
  file's own.
- `unit` (`"in"` | `"mm"`), `margin`, `gap` (number or null): the blank round
  each page's edge, and between images. Null gives 0.25 in and 0.125 in, or
  6 mm and 3 mm.
- `cut_lines` (bool): a thin dashed line round each image.
- `print_note` (bool): "Print at 100% (actual size)" in each page's bottom
  margin, when the margin has room for it.
- `background_clean_mode`, `background_tolerance`, `background_feather`: as
  for `/generate`.

**Response fields**
- `success` (bool), `total_images` (int): images placed
- `output_path` (str), `output_files` (list[str]): the PDFs
- `pdfs` (list): per PDF, `paper`, `paper_name`, `file`, `pages`, `file_size`
  (bytes; Etsy takes files of up to 20 MB), `turned_files` and `shrunk_files`
- `images_skipped` (int), `skipped_files` (list[str]): files that couldn't be read
- `no_dpi_files` (list[str]): images printed at 300 DPI because they carry none
- `dpi` (int or null), `backgrounds_cleaned` (int), `message` (str)

### `POST /api/jobs/print-sheets-batch`
The same for each selected bundle, into `<created_output_root_path>/<bundle>`.
It takes `parent_folder_path`, `created_output_root_path` and
`selected_subfolders` as `/upscale-images-batch` does, and the options of
`/print-sheets`. Its `bundle_results` give each bundle's `folder_name`,
`success`, `total_images`, `output_path`, `output_files`, `pdfs`,
`images_skipped` and `message`.

### Background runs: `POST /api/jobs/runs/...`
A batch can take minutes, half an hour for many bundles upscaled 4x, and the
endpoints above answer only once it is done. These start the same job in the
background instead and answer at once, so its progress can be shown:

- `POST /api/jobs/runs/generate` (one bundle's sheets, and its video)
- `POST /api/jobs/runs/generate-all-folders`
- `POST /api/jobs/runs/generate-cover-collage` (one bundle's cover)
- `POST /api/jobs/runs/generate-cover-collage-batch`
- `POST /api/jobs/runs/upscale-images-batch`
- `POST /api/jobs/runs/upscale-images` (one bundle, whose images are counted)
- `POST /api/jobs/runs/print-sheets-batch`
- `POST /api/jobs/runs/print-sheets` (one bundle, whose images are counted)

Each takes the same request body as the endpoint of the same name without
`/runs`, and checks it the same way first, so a bad request is still a `400`.
A good one answers `202` with the run's status. One run goes at a time: while
one does, starting another answers `409`.

### `GET /api/jobs/runs/{run_id}`
A run's status, to ask after every second or so:
- `run_id` (str)
- `kind` (`"sheets"` | `"cover"` | `"upscale"` | `"print"`)
- `batch` (bool): false for one bundle
- `status` (`"running"` | `"done"` | `"failed"`)
- `bundles_total`, `bundles_done` (int)
- `bundle_number` (int | null), `bundle_name` (str | null): the bundle being
  worked on, counted from 1, while the run is going
- `step` (str | null), `step_done`, `step_total` (int | null): what that
  bundle is doing and where, such as `"Upscaling images 2x into the PNG and
  JPG folders"`, `"Laying out the cover"` or `"Saving the sheets in
  ---Ready---"`, and how many of its images or sheets are done, when they are
  counted
- `elapsed_seconds` (float)
- `result` (object | null): once `done`, the response the endpoint without
  `/runs` would have given, with each bundle's own outcome in it
- `error` (str | null): why a `failed` run stopped

Runs are kept in memory, so they are forgotten when Pasteup stops: a run id it
doesn't know answers `404`, which means a restart stopped that run part way.
Whatever it finished by then is in the output folder.

### `GET /api/jobs/runs/latest`
The run started last, in the same shape, or `204` with no body if nothing has
been started since Pasteup started. The page asks on loading, so a reload
during a batch goes back to showing its progress.

---

## Using the app
1. Run `pasteup`; it opens in your browser.
2. **Pick your clip art.** Choose **One bundle** (a folder of images) or **Many
   bundles** (a folder with one folder inside per bundle), then click
   **Browse…** and choose it in the folder window that opens (Finder's on
   macOS, File Explorer's on Windows); Pasteup scans it straight away. Or type
   or paste its path and click **Scan folder**.
   Results go in a `---Created---` folder next to it, unless you choose
   another under **Saves to**, by typing or with its own **Browse…**. Pasteup
   remembers that choice for the folder you scanned. **Open in Finder** (**Open
   in File Explorer** on Windows, **Open folder** on Linux) shows that folder.
   A bundle can keep its images loose, or in format folders such as
   `PNG Files` and `JPG Files`.
   - One bundle: **Folder check** says how many images it found and how many
     full sheets of 12 they make. If the folder holds only other folders, pick
     one under **Choose folders**.
   - Many bundles: every bundle inside is listed, picked and checked in one go.
     Untick any you want to skip. A bundle that fails its check can be unticked,
     or fixed and checked again with **Check selected bundles**.
   - **Resize or change format** then appears, for when bigger images or
     another format is all you need: pick a **Size** (the same, or 2x, 3x or
     4x bigger) and what to **Save as** (PNG and JPG, PNG or JPG). Same size
     and JPG gives a JPG of each PNG (`POST /api/jobs/upscale-images`, or
     `POST /api/jobs/upscale-images-batch`). No sheets or cover needed.
3. **Set up the page.** Size, units, DPI and format apply to sheets and covers
   alike, and DPI to resized images too. **Watermark** puts your text in the
   corner of every sheet and cover; Pasteup remembers it. **Clean up white backgrounds** can
   make near-white backgrounds pure white or transparent.
4. **Make your images.** They go in **Saves to**, or in the folder chosen in
   **Listing images go to**: upscale into `-Done-` and make listing images
   into `---Ready---` from one scan.
   - **Preview sheets:** every image (`POST /api/jobs/generate`, or
     `POST /api/jobs/generate-all-folders` for many bundles), as a
     **Showcase**, side by side filling each sheet, up to **Most images a
     sheet** on each, or in a **Grid of 12**, optionally with a part-filled
     last page. Either can come with an MP4 preview video.
   - **Cover collage:** one cover in the chosen layout
     (`POST /api/jobs/generate-cover-collage`, or
     `POST /api/jobs/generate-cover-collage-batch`), with a title panel whose
     lines and fonts you choose. A preview shows it first
     (`POST /api/jobs/preview-cover-collage`); **Shuffle** picks other images,
     and **Make cover** saves the cover shown. **Only use certain images**
     limits it to the files you name.
   - **Print sheets (PDF):** a PDF for **US Letter** and one for **A4**, or
     either, with every image at its real size, to sell as a printable
     (`POST /api/jobs/print-sheets`, or `POST /api/jobs/print-sheets-batch`).
     Leave **DPI** empty to print each image at the DPI saved in it, or give
     one for every image. **Spacing and cut lines** sets the margin, the gap
     between images and dashed cut lines; **Remind buyers to print at 100%**
     adds a line saying so in each page's margin. Of step 2, only **Clean up
     white backgrounds** applies: its page size and DPI are for listing images.
   Making anything shows which bundle it's on, what it is doing there (laying
   out, saving into which folder, making the video), how many are left and
   how long it has taken. Reloading the page keeps showing it.
5. **Your files** lists what was made and where it was saved; **Copy** puts a
   path on the clipboard, and **Open** shows the folder in Finder or File
   Explorer.

On a wide window, **Folder check** stays in view beside steps 1 and 2, and
**Your files** beside step 3. Scrolled out of view, what they say shows in a
bar pinned to the top of the window: the folder checked, and what a job is
doing with its progress, then how it ended, with **See your files**.

The **Chalkboard** button switches to a dark theme, and the choice is
remembered. Until you pick one, the page follows your system setting.

---

## Known Constraints
- The grid is fixed to **4 columns x 3 rows** (12 images per page).
- A showcase can't fill a page that its images' shapes don't suit, such as two
  wide pieces on a square page: what's left is spread evenly rather than left
  in one band.
- A scan reads a bundle's own folder and its format folders, not folders
  further down.
- In the grid, trailing images that do not fill a complete page are left out by
  default; the response reports how many. Set `include_partial_page: true` to render that final
  page with its unused cells left white.
- Upscaling resamples each image: edges stay smooth, but no detail is added,
  so at 4x clip art looks soft. AI upscalers can invent detail; Pasteup has
  none built in.

---

## Troubleshooting

### `pasteup` runs an old version
An earlier `pip install` of Pasteup can come first on your PATH. List every
copy with `type -a pasteup` (macOS, Linux) or `where pasteup` (Windows), and
remove the old one with `pip uninstall pasteup` in the environment it belongs
to. `pasteup --version` then shows the version pipx or uv installed.

### Transparent PNGs used to come out with a black background
Fixed. Transparent areas are composited onto the page's white rather than having
the alpha channel dropped, which is what left `(0, 0, 0)` showing through. This
covers RGBA, greyscale+alpha and palette PNGs carrying a `transparency` entry.

### The exported page opens at the wrong physical size
Check `dpi`. A page with no resolution metadata is read at 72 DPI, so a
`3000x4000` export measures 41.7 x 55.6 in instead of 10 x 13.3 in. Exports now
carry `dpi` (default 300); set `page_unit` to `in` or `mm` to give the page size
in physical units directly.

### Background cleaning did nothing
The image's border has to read as near-white before anything is cleaned — a
full-bleed photograph has no background to remove, and is returned untouched
rather than partially eaten. Lower `background_tolerance` for a greyer
background, or check the response message, which says which case applied.

### Background cleaning ate part of the subject
Raise `background_tolerance`. Note that only pixels connected to the border are
ever cleaned, so an enclosed light area (the inside of a ring, a white label on a
dark product) is safe regardless of tolerance.

### The preview video was not created
The pages are still exported; the response message gives the reason in
ffmpeg's own words. The usual cause is ffmpeg missing from `PATH` (install it,
then restart the app so it is found).

### Generation fails with "Computed cell size is invalid"
The margin and gaps leave no room for a 4x3 grid on the page. Reduce `margin`
or `gap`, or enlarge the page.

### Some images are missing from the output
In the grid layout, trailing images that do not fill a complete 12-image page
are left out by default; a showcase places every image. The response's `images_dropped` says how many; set
`include_partial_page: true` (in the app, tick **Include a part-filled last
page**) to render them on a final, partly-filled page.

### Invalid folder path
Symptoms:
- Scan response has `valid: false`
- Message such as:
  - `Invalid folder path.`
  - `Folder does not exist: ...`
  - `Path is not a folder: ...`

Fixes:
- Confirm absolute path is correct.
- Ensure the path exists on the same machine running the app.
- Use a directory path, not a file path.

### Empty scan results
Symptoms:
- `valid: false`
- `image_count: 0`
- Message: `No supported image files found (.jpg, .jpeg, .png, .webp).`

Fixes:
- Confirm files are directly in the selected folder, or in format folders
  inside it named like `PNG Files` or `JPG`.
- Confirm extensions are supported.
- Check the files aren't hidden: names starting with a dot are skipped.

### Permission errors
Symptoms:
- Scan/generate fails when reading input files or writing output files.
- Some unreadable images are skipped during generation.

Fixes:
- Verify read permission on input folder and files.
- Verify write permission on output folder.
- Try a user-owned directory (for example inside your home directory).

### "Pasteup isn't allowed to open" Desktop, Documents or Downloads on a Mac
macOS asks before a program reads these folders, and Pasteup reads them as the
terminal app it runs in (Terminal, for the `pasteup --shortcut` launcher). If
that was refused, turn the folder on for your terminal app under **System
Settings › Privacy & Security › Files and Folders**, then restart Pasteup.

---

## How images are loaded
Opening, background cleaning and page geometry live in
[mullion](https://github.com/sigrix-io/mullion), a small library Pasteup
depends on (`mullion~=0.2.1`, from PyPI).

`mullion.open_path()` is the one place a source image is opened. It composites
transparency onto white (a bare `convert("RGB")` drops the alpha and leaves the
black underneath showing) and applies EXIF orientation, so a phone photo is not
placed sideways. `mullion.clean_background()` is the border-seeded cleaner
described above, and `mullion.resolve_page_geometry()` turns `page_unit` and
`dpi` into the pixel size the exporter stamps. mullion's own suite tests these
directly; Pasteup's tests check the same claims through its composer and
exporter, so a bad mullion upgrade still fails here.

---

## License
Apache License 2.0, see [LICENSE](https://github.com/ftymoshchuk/pasteup/blob/main/LICENSE). Security reports:
see [SECURITY.md](https://github.com/ftymoshchuk/pasteup/blob/main/SECURITY.md).

The handwriting fonts the app ships with, [Caveat](https://fonts.google.com/specimen/Caveat)
and [Patrick Hand](https://fonts.google.com/specimen/Patrick+Hand), are under the
SIL Open Font License 1.1; their licence texts are in
[src/pasteup/static/fonts](https://github.com/ftymoshchuk/pasteup/tree/main/src/pasteup/static/fonts). They are bundled rather
than fetched, so the app needs no internet connection. The one thing that uses
it, the update check, is skipped when offline.
