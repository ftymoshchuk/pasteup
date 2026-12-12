# Changelog

All notable changes to Pasteup are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). While Pasteup is
0.x, a minor version may change behaviour.

## [Unreleased]

## [0.7.0] - 2026-12-12

### Added
- **Print sheets (PDF)** for junk journal kits, ephemera and other
  printables: a PDF for US Letter and one for A4 with every image at its real
  size, ready to print and cut out. Each prints at its pixels over the DPI
  saved in it (300 for a file with none), or at one DPI given for every image.
  Pages are filled to waste as little paper as possible, each row of images
  sharing its top edge to cut along; an image too big for the paper is turned
  to fit, or else shrunk, and the result says which. Optional dashed cut
  lines, and a line in the margin asking buyers to print at 100%; the PDF also
  asks print dialogs for actual size. Says when a PDF is over the 20 MB Etsy
  takes for a file. For one bundle or many, in the background with progress.
  (`POST /api/jobs/print-sheets`, `POST /api/jobs/print-sheets-batch` and
  their `/runs/` forms)
- **Watermark** in step 2: your shop's name, or any short text, in the bottom
  right corner of every preview sheet and cover, and on the cover preview, so
  listing images are marked as yours. Remembered for next time; print sheets
  are never marked. The app Pasteup grew out of stamped one shop's name on
  its grid pages; this is the seller's own. (`watermark` on the sheet and
  cover requests)
- **Chalkboard theme** is back: a dark theme from the button in the header,
  remembered for next time. Until you pick one, the page follows your
  system's light or dark setting.
- **Listing images go to**, in step 3: a folder of their own for preview
  sheets, covers and print sheets, such as `---Ready---`, while resized images
  go in **Saves to**. With one folder for everything, the sheets and cover
  made after an upscale went in with the upscaled images. Remembered for the
  folder scanned; empty, everything goes in **Saves to** as before.
- **Status bar** pinned to the top of the window: the folder checked, while
  **Folder check** is scrolled out of view, and what a job is doing, while
  **Your files** is: its progress bar, and its step, such as "Upscaling
  images 2x into the PNG and JPG folders" or "Saving the sheets in
  ---Ready---", then how it ended, with **See your files**. Starting a job no
  longer scrolls the page down to **Your files**.
- One bundle's preview sheets and cover run in the background too, so they
  show their progress (`POST /api/jobs/runs/generate`,
  `POST /api/jobs/runs/generate-cover-collage`).

### Fixed
- **Folder check** and **Your files** stay in view beside their steps on a
  wide window, as they were meant to: a later style made them scroll away.
  Taller than the window, they scroll inside.
- **PNGs read as the DPI asked for**, as JPGs do. A PNG holds whole pixels per
  metre, and 300 DPI was held as 299.9994: 299 in programs that drop the
  decimals. It is now rounded up, to read as 300.02. A PNG copied at the same
  size also had its EXIF resolution left at 72, which some programs show; it
  is now set too.

## [0.6.0] - 2026-12-08

### Added
- The page says which version of Pasteup you are running, at the top, and
  whether a newer one is out, with the command that updates it. The newest
  release is asked of PyPI after the page has loaded, at most every six hours;
  offline, the page shows the version and nothing more. Set
  `PASTEUP_NO_UPDATE_CHECK=1` to never ask. (`GET /api/jobs/version`)

### Changed
- Upscaling a bundle that has images loose in its folder beside `PNG Files`
  and `JPG Files` folders now says that the folders' images were left out and
  only the loose ones were upscaled, on the result and for that bundle in a
  batch. Nothing said so before. (`skipped_folders_note` on the upscale
  responses)

## [0.5.0] - 2026-11-29

### Added
- Covers have a title panel over their centre: the bundle's title (its folder's
  name without its number), its count, a subtitle and a small line, each
  filled in and editable, or left out when emptied. In **Many bundles**, each
  bundle's title and count are its own. (`cover_title` on the cover requests;
  #25 asks for this text, on a layout of its own still to come.)
- The title's font and the text's font can be any of Pasteup's own two or any
  font installed on the computer, including fonts bought and installed for a
  shop. The choice is remembered. (`GET /api/jobs/fonts`)
- The cover is previewed on the page before it's saved, and redrawn as its
  lines and fonts change; **Shuffle** picks other images, and **Make cover**
  saves exactly the cover shown. (`POST /api/jobs/preview-cover-collage`,
  `seed` on the cover requests)
- **DPI** in **Resize or change format**, where it used to come from step 2's
  page set-up further down. Left empty, each file keeps its own. (`dpi: null`
  on the upscale requests)
- The folder check shows the images' sizes in pixels, the DPI they carry now,
  and how big they print at the DPI in **Resize or change format**.
- After resizing, the result shows the DPI the files carry and the largest and
  smallest in pixels, inches and centimetres, read back from the files saved.
  (`image_sizes` on the scan and upscale answers)
- The footer names the version of Pasteup that served the page, so a tab
  still showing an older Pasteup, one left running after an upgrade, says so.

### Changed
- With **Same size**, a PNG or JPG already in its format now gets the DPI
  asked for, keeping its pixels exactly: only the DPI written in it changes
  (the PNG's pHYs chunk; the JPG's JFIF header, EXIF resolution and Photoshop
  resolution where it has them), without saving it again. It used to be copied
  as it was, so its DPI never changed. Send `dpi: null` to copy it as before.
- A click in the **Bundle folder** or **Saves to** field opens your computer's
  folder window, as **Browse…** does, where it used to only put the cursor
  there. Once the field has the cursor, a click places it as before, so a path
  can still be typed or pasted: close the window without choosing, or reach the
  field with Tab.

### Fixed
- A preview video could fail on a Mac with ffmpeg installed: Pasteup looked for
  it only on PATH, which a Pasteup started from a launcher may not share with
  Terminal. It now also looks where Homebrew and MacPorts put it. An ffmpeg
  built without libx264 uses Apple's encoder or OpenH264 instead of failing
  with "Unknown encoder".
- Without ffmpeg, the page says so beside **Also make a preview video**, with
  the command to install it, instead of only after the sheets are made; the
  box is switched off until it's installed.
- After an upgrade, the page could go on running the previous version's
  script until the browser's copy of it expired, with nothing to say so: a
  click in **Bundle folder** only put the cursor there, as before. The page
  now asks for its script and style sheet by an address that changes with
  their contents, and Pasteup tells the browser to check its files before
  reusing them; one that hasn't changed is not sent again.
- A JPG whose EXIF has no resolution reads as carrying no DPI, not as 72 DPI.

## [0.4.0] - 2026-11-29

### Added
- **Browse…** opens your computer's own folder window to choose the bundle
  folder or **Saves to**: Finder's on macOS, File Explorer's on Windows, and
  your desktop's on Linux, through `zenity` or `kdialog`. Where it can't show
  one, as on a computer without a desktop or for a browser on another
  computer, Pasteup's own folder browser opens as before.
  (`POST /api/jobs/pick-folder`)
- **Open in Finder** beside **Saves to** (**Open in File Explorer** on
  Windows, **Open folder** on Linux), and **Open** beside each folder in
  **Your files**, show the folder in your file manager.
  (`POST /api/jobs/open-folder`)
- Images can keep their size and change only their format, such as a JPG of
  each PNG, and can be saved as PNG only or JPG only, as well as both.
  (`scale: 1` and `save_as` on the upscale requests)

### Changed
- Upscaling has moved from step 3 to step 1, as **Resize or change format**,
  offered as soon as the folder checks out: making bigger images, or another
  format, no longer means going past the page set-up and sheets.

## [0.3.0] - 2026-11-28

### Added
- A bundle can keep its images in format folders, such as `PNG Files` beside
  `JPG Files`, as clip art is often sold. It used to fail its check with "No
  supported image files were found at the top level". Sheets and covers use
  its PNG folder, so each item shows once; upscaling copies each format folder
  in its own format.
- **Saves to** can be changed, by typing or with a **Browse…** of its own,
  instead of always being a `---Created---` folder next to the folder scanned.
  The page remembers the choice for that folder. An output folder inside the
  folder of bundles, such as a `-Done-` folder, is no longer listed as a
  bundle.
- **Showcase** preview sheets: every image, trimmed to its content, side by
  side in rows (or columns) that fill each sheet, shared evenly over the
  fewest sheets that hold up to **Most images a sheet**: 14 make two sheets of
  7. Nothing is cropped, overlaps or left out. It's the app's layout from now
  on; **Grid of 12** is still there. (`layout`, `images_per_page`)
- Making images for many bundles, or upscaling, now shows how far it has got:
  which bundle it's on, how many are left, how many of a bundle's images are
  upscaled, and how long it has taken, where it used to say only "Working…"
  until the end. Reloading the page keeps showing it. If Pasteup is stopped
  part way, the page says so instead of waiting forever.
  (`POST /api/jobs/runs/...`, `GET /api/jobs/runs/{run_id}`)

### Changed
- Upscaled images go straight into `PNG` and `JPG` folders inside the bundle's
  output folder, without an `Upscaled` folder around them.

### Fixed
- In **Many bundles** mode, a bundle with the same name as the output folder
  was left out even when the output folder was somewhere else.

## [0.2.0] - 2026-10-16

### Added
- **Browse…** beside the folder field opens a folder browser, so a folder can be
  picked instead of typed. It opens at the folder in the field, or at your home
  folder, says how many images the folder you're in holds, and scans the one
  you choose. Typing or pasting a path still works.
  (`POST /api/jobs/browse-folder`)
- Upscaled images, from a tile of their own in step 3: every image of a bundle,
  or of each picked bundle, made 2x, 3x or 4x bigger and saved in an
  `Upscaled` folder as a PNG, which keeps any transparency, and a JPG on
  white. (`POST /api/jobs/upscale-images`, `POST /api/jobs/upscale-images-batch`)

### Fixed
- Hidden files are no longer counted as images. A Mac writes a hidden `._`
  file beside the files it copies to an exFAT or FAT32 drive or to some network
  shares, so such a bundle could scan as twice its size, and making sheets then
  reported the extra files as unreadable.
- Hidden folders, such as the `.Spotlight-V100` and `.Trashes` a Mac keeps on
  those drives, and the `__MACOSX` folder left by unpacking a zip made on a
  Mac, are no longer offered as bundles. Covers no longer take images from
  them, nor from a `---Created---` folder inside the bundle.
- After a scan or making images, keyboard focus returns to the button that
  started it, instead of falling back to the top of the page.

## [0.1.0] - 2026-10-16

The first release on PyPI.

### Added
- Preview sheets: every image of a bundle in 4x3 grids on a white page, as PNG
  or JPG, sized in pixels, inches or millimetres, with the DPI stamped into
  the file. A part-filled last page is optional.
- Cover collages in three layouts, optionally limited to images you name.
- Preview videos: an MP4 slideshow of the sheets, as long as you ask, with a
  crossfade or flip between them. Needs ffmpeg.
- Batch mode: every bundle folder inside a folder, listed, checked and made in
  one go.
- Image clean-up: transparent PNGs land on white, phone photos are turned
  upright, and near-white backgrounds can be made pure white or transparent.
- A hand-drawn browser interface in three steps, with each result beside the
  step that made it. It runs entirely on your computer and needs no internet
  connection.
- The `pasteup` command opens the app in your browser, reuses a copy that is
  already running and moves to a free port when another program has 8000.
  `pasteup --shortcut` makes a double-click launcher.

[Unreleased]: https://github.com/ftymoshchuk/pasteup/compare/v0.7.0...HEAD
[0.7.0]: https://github.com/ftymoshchuk/pasteup/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/ftymoshchuk/pasteup/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/ftymoshchuk/pasteup/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/ftymoshchuk/pasteup/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/ftymoshchuk/pasteup/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/ftymoshchuk/pasteup/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/ftymoshchuk/pasteup/releases/tag/v0.1.0
