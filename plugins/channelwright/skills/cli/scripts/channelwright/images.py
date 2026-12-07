"""Thumbnail helpers: generate, fit to YouTube's spec, preview at feed size, render SVG.

`generate` talks to the OpenAI Images API and needs an OpenAI key, from
OPENAI_API_KEY or saved by the connect page. Every other helper works
offline. Pillow is used when it is installed; ffmpeg is the fallback for
fitting.
"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

from . import config, keys, transport


def _pip(package: str) -> str:
    """Install hint that names the interpreter running cw, so it is right on every OS."""
    python = f'"{sys.executable}"' if sys.executable else "python3"
    return f"`{python} -m pip install {package}`"


DEFAULT_MODEL = "gpt-image-2.6-sunburst"
THUMB_WIDTH, THUMB_HEIGHT = 1280, 720
MAX_BYTES = 2_000_000  # stay under YouTube's 2 MB thumbnail limit


class MissingDependency(Exception):
    """A key or an optional program needed for this command is not available."""


def _pillow():
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return None
    return Image


def _run(command: list) -> None:
    result = subprocess.run(command, capture_output=True)
    if result.returncode != 0:
        tail = result.stderr.decode("utf-8", "replace").strip().splitlines()[-3:]
        raise RuntimeError(f"{command[0]} failed: {' | '.join(tail)}")


def generate(
    prompt: str,
    out_dir: Path,
    count: int = 1,
    model: str | None = None,
    size: str = "1536x1024",
    quality: str = "medium",
    prefix: str = "art",
) -> dict:
    """Create images with the OpenAI Images API and save them as PNG files."""
    key = keys.get("openai")
    if not key:
        raise MissingDependency(
            "No OpenAI key is connected. Run `connect` to add one on the local connect page "
            "(never paste it into a chat), set OPENAI_API_KEY, or use another thumbnail source."
        )
    if not prompt.strip():
        raise ValueError("The prompt is empty.")
    model = model or os.environ.get("CHANNELWRIGHT_IMAGE_MODEL") or DEFAULT_MODEL
    response = transport.call_json(
        "POST",
        config.openai_base() + "/images/generations",
        body={
            "model": model,
            "prompt": prompt,
            "n": count,
            "size": size,
            "quality": quality,
            "output_format": "png",
        },
        token=key,
        retries=2,
        timeout=600,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for index, item in enumerate(response.get("data") or [], start=1):
        encoded = item.get("b64_json")
        if not encoded:
            continue
        target = out_dir / f"{prefix}-{index:02d}.png"
        target.write_bytes(base64.b64decode(encoded))
        files.append(str(target))
    if not files:
        raise transport.ApiError(502, "The image API returned no image data.")
    return {
        "files": files,
        "model": model,
        "size": response.get("size", size),
        "quality": response.get("quality", quality),
        "usage": response.get("usage"),
    }


def fit(
    source: Path,
    destination: Path,
    width: int = THUMB_WIDTH,
    height: int = THUMB_HEIGHT,
    max_bytes: int = MAX_BYTES,
) -> dict:
    """Centre-crop to 16:9, resize, and save under the size limit (PNG, else JPEG)."""
    image_module = _pillow()
    destination.parent.mkdir(parents=True, exist_ok=True)
    if image_module is None:
        return _fit_ffmpeg(source, destination, width, height, max_bytes)
    with image_module.open(source) as opened:
        image = opened.convert("RGB")
    target_ratio = width / height
    current_width, current_height = image.size
    if current_width / current_height > target_ratio:
        new_width = round(current_height * target_ratio)
        left = (current_width - new_width) // 2
        image = image.crop((left, 0, left + new_width, current_height))
    else:
        new_height = round(current_width / target_ratio)
        top = (current_height - new_height) // 2
        image = image.crop((0, top, current_width, top + new_height))
    resample = getattr(image_module, "Resampling", image_module).LANCZOS
    image = image.resize((width, height), resample)

    if destination.suffix.lower() == ".png":
        image.save(destination, "PNG", optimize=True)
        if destination.stat().st_size <= max_bytes:
            return _fit_result(destination, width, height)
        destination.unlink()
        destination = destination.with_suffix(".jpg")
    for quality in (92, 88, 84, 80, 75, 70, 60):
        image.save(destination, "JPEG", quality=quality, optimize=True, progressive=True)
        if destination.stat().st_size <= max_bytes:
            break
    return _fit_result(destination, width, height)


def _fit_result(destination: Path, width: int, height: int) -> dict:
    size = destination.stat().st_size
    return {
        "file": str(destination),
        "width": width,
        "height": height,
        "bytes": size,
        "under_2mb": size <= MAX_BYTES,
    }


def _fit_ffmpeg(source: Path, destination: Path, width: int, height: int, max_bytes: int) -> dict:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise MissingDependency(f"Fitting a thumbnail needs Pillow ({_pip('pillow')}) or ffmpeg.")
    destination = destination.with_suffix(".jpg")
    scale = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
    for quality in (2, 4, 6, 9, 12):
        _run(
            [
                ffmpeg,
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(source),
                "-vf",
                scale,
                "-frames:v",
                "1",
                "-q:v",
                str(quality),
                str(destination),
            ]
        )
        if destination.stat().st_size <= max_bytes:
            break
    return _fit_result(destination, width, height)


def contact_sheet(sources: Iterable[Path], destination: Path) -> dict:
    """Show each thumbnail at feed sizes on dark and light backgrounds, for a legibility check."""
    image_module = _pillow()
    if image_module is None:
        raise MissingDependency(f"The contact sheet needs Pillow ({_pip('pillow')}).")
    sources = list(sources)
    if not sources:
        raise ValueError("Give at least one image.")
    sizes = [(320, 180), (168, 94)]
    backgrounds = [(15, 15, 15), (255, 255, 255)]
    pad = 16
    row_height = sizes[0][1] + 2 * pad
    block_width = sum(size[0] for size in sizes) + (len(sizes) + 1) * pad
    sheet = image_module.new("RGB", (block_width * len(backgrounds), row_height * len(sources)))
    resample = getattr(image_module, "Resampling", image_module).LANCZOS
    for row, source in enumerate(sources):
        with image_module.open(source) as opened:
            image = opened.convert("RGB")
        for column, background in enumerate(backgrounds):
            x = column * block_width
            y = row * row_height
            sheet.paste(background, (x, y, x + block_width, y + row_height))
            cursor = x + pad
            for size in sizes:
                sheet.paste(image.resize(size, resample), (cursor, y + pad))
                cursor += size[0] + pad
    destination.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(destination, "PNG")
    return {
        "file": str(destination),
        "rows": [str(source) for source in sources],
        "columns": "320x180 and 168x94 on dark, then on light",
    }


def render_svg(
    source: Path, destination: Path, width: int = THUMB_WIDTH, height: int = THUMB_HEIGHT
) -> dict:
    """Rasterise an SVG with whichever renderer is installed."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    rsvg = shutil.which("rsvg-convert")
    inkscape = shutil.which("inkscape")
    magick = shutil.which("magick")
    if rsvg:
        _run([rsvg, "-w", str(width), "-h", str(height), str(source), "-o", str(destination)])
        renderer = "rsvg-convert"
    elif inkscape:
        _run(
            [
                inkscape,
                str(source),
                "--export-type=png",
                f"--export-filename={destination}",
                "-w",
                str(width),
                "-h",
                str(height),
            ]
        )
        renderer = "inkscape"
    elif magick:
        _run(
            [
                magick,
                "-background",
                "none",
                str(source),
                "-resize",
                f"{width}x{height}!",
                str(destination),
            ]
        )
        renderer = "magick"
    else:
        try:
            import cairosvg  # type: ignore
        except ImportError as exc:
            raise MissingDependency(
                "Rendering SVG needs one of: rsvg-convert (librsvg), inkscape, ImageMagick, "
                f"or {_pip('cairosvg')}."
            ) from exc
        cairosvg.svg2png(
            url=str(source), write_to=str(destination), output_width=width, output_height=height
        )
        renderer = "cairosvg"
    return {"file": str(destination), "renderer": renderer, "width": width, "height": height}


def frame(video: Path, at: str, destination: Path) -> dict:
    """Save one frame of a video as an image."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise MissingDependency("Extracting a frame needs ffmpeg.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    _run(
        [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-ss",
            at,
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(destination),
        ]
    )
    return {"file": str(destination), "at": at}
