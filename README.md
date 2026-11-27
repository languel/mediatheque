# Mediathèque

A personal, public archive of teaching media — early film, chronophotography, animated GIFs, still images, audio, 3D GLB models, Gaussian splats (`.spz`), SVG vectors, and text. Served statically from GitHub Pages with `Access-Control-Allow-Origin: *` so any page, sketch, or tool (Genereti's 2D stream, p5.js, Three.js, or student homework) can stream or download an item by a stable URL with full provenance and attribution.

## Quick Start

### 1. Add Media (`Drop to Publish`)

1. Drop files (or collection folders) into `inbox/` with optional sidecars (`<name>.source.txt`, `<name>.json`, or saved Wikimedia/Archive HTML):
   ```bash
   cp path/to/media.webm inbox/
   ```
2. Run ingest to probe, generate web derivatives (`media.*`, `proxy.webm`, `poster.webp`, `thumb.webp`), run analyzers, and create `items/<id>/item.json`:
   ```bash
   .venv/bin/python tools/ingest.py
   ```
3. Fill in or verify `source`, `rights`, `tags`, and `demos` in `items/<id>/item.json`, then publish and rebuild the catalogs:
   ```bash
   .venv/bin/python tools/ingest.py --publish <id>
   .venv/bin/python tools/build.py
   .venv/bin/python tools/check.py
   ```

> **Note on Gaussian Splats (`.spz`)**: The gallery renders `.spz` items interactively with Spark.js (`@sparkjsdev/spark` 2.4.0). `tools/analyzers/probe.py` and `tools/analyzers/render.py` support both gzip-compressed SPZ v2/v3 and ZSTD-compressed SPZ v4 (`NGSP` header; requires Python 3.14+ `compression.zstd` when rendering SPZ v4 previews locally).

### 2. Clips & GIF Sprite Sheets

- **Propose and cut clips** for a video or audio item:
  ```bash
  .venv/bin/python tools/ingest.py --clips sandow-1894
  .venv/bin/python tools/build.py
  ```
- **Generate a sprite sheet (`sheet.png`) and numbered frame archive (`frames.zip`)** for an animated GIF:
  ```bash
  .venv/bin/python tools/ingest.py --frames muybridge-human-male-walking-animated
  ```

### 3. CLI & Agent Search

Query the catalog from the terminal with `tools/media.py` or `jq`:

```bash
# Search public-domain walking animations under 5 seconds
.venv/bin/python tools/media.py search "walking" --kind animation --pd --max-duration 5

# Search items or clips suited for pose estimation
.venv/bin/python tools/media.py search --demo pose

# Inspect an item or clip record
.venv/bin/python tools/media.py get sandow-1894
.venv/bin/python tools/media.py get sandow-1894/01

# Print plain-text or Markdown credit lines for item IDs or URLs
.venv/bin/python tools/media.py credit sandow-1894 muybridge-race-horse-animated --markdown
```

Agents and scripts should read:
- [`llms.txt`](llms.txt) — schema, controlled vocabulary, URL patterns, and query recipes
- [`catalog.json`](catalog.json) — compact index of all published items and clips
- [`catalog.jsonl`](catalog.jsonl) — one full `item.json` record per line
- `items/<id>/item.json` — authoritative per-item metadata and provenance

### 4. Stable URLs & CORS

- **GitHub Pages (Primary)**:
  - Web stream: `https://languel.github.io/mediatheque/items/<id>/media.<ext>`
  - Perception proxy (768px, 15fps WebM): `https://languel.github.io/mediatheque/items/<id>/proxy.webm`
  - Original GIF: `https://languel.github.io/mediatheque/items/<id>/original.gif`
  - Clip file: `https://languel.github.io/mediatheque/items/<id>/clips/<nn>.webm`
  - Thumbnail: `https://languel.github.io/mediatheque/items/<id>/thumb.webp`
- **jsDelivr CDN (Versioned, up to 20 MB)**:
  - `https://cdn.jsdelivr.net/gh/languel/mediatheque@main/items/<id>/media.<ext>`
- **GitHub Raw (Fallback)**:
  - `https://raw.githubusercontent.com/languel/mediatheque/main/items/<id>/media.<ext>`

### 5. Local Gallery Preview

Serve the repository root with any static HTTP server:

```bash
python3 -m http.server 8000
# Open http://localhost:8000/site/
```

## Sound and modular patches

- **Sound** (collection `sound`): public-domain recordings used in the Artist Model Studio sound lessons (Edison cylinders of 1888, the Voyager Golden Record, NASA sonifications), and samples synthesized by `tools/synth_samples.py` (CC0): test signals, noise, plucked strings, drums, a drum loop, a bell, a drone and an impulse response. Loops are seamless in `original.wav` (the mp3 adds a little silence at the start).
  ```bash
  .venv/bin/python tools/synth_samples.py   # writes inbox/synth-*.wav with sidecars; then ingest as usual
  ```
- **Cardinal patches** (kind `patch`, collection `cardinal`): `.vcv` patches for [Cardinal](https://github.com/languel/cardinal-webmcp), the browser build of VCV Rack used in class. Each opens in the classroom rack from its page (**Open in Cardinal**, the catalog's `open_url`: `https://languel.github.io/cardinal-webmcp/?patchurl=<URL-encoded media.vcv URL>`). The basic patches use only Fundamental and Cardinal modules, so they open in any Cardinal; they are written by `tools/make_cardinal_patches.py`. Ingest reads a patch's modules and cables and draws a diagram of it for its thumbnail.

## Rights

Mediathèque is a US-based personal and teaching archive, and its rights are assessed under US law. Every item says what it is and where it came from (`rights` and `source` in its `item.json`, shown in the gallery).

- **Public domain** means public domain in the United States. Most items are public domain almost everywhere. Some are public domain in the US only: they carry the license `PD-US-expired` and the keyword `US public domain only`, and their notes say where they are still protected and until when. If you are outside the US, check the law where you live before reusing them.
- **Excerpts, not whole works**, for anything still protected somewhere: short clips (about 30 seconds or less), picture only, with no later scores or soundtracks.
- **Credit** every item you use with its `credit` line.
- **Removal:** if you hold rights in something here and want it taken down, [open an issue](https://github.com/languel/mediatheque/issues) and it will be removed promptly.

