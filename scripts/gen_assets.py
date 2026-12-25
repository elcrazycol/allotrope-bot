#!/usr/bin/env python3
"""Generate the Allotrope bot banner and avatar from the brand logo.

Requires `rsvg-convert` (librsvg) to rasterize SVG. The generated PNGs are
committed to the repository, so this script is only needed when editing the
brand artwork.
"""

from __future__ import annotations

import base64
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
LOGO = ASSETS / "logo.png"


def data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def banner_svg() -> str:
    logo = data_uri(LOGO)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     width="1200" height="600" viewBox="0 0 1200 600">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#070b12"/>
      <stop offset="0.52" stop-color="#0a1220"/>
      <stop offset="1" stop-color="#0d1022"/>
    </linearGradient>
    <linearGradient id="brand" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#5eead4"/>
      <stop offset="0.34" stop-color="#38bdf8"/>
      <stop offset="0.68" stop-color="#818cf8"/>
      <stop offset="1" stop-color="#c084fc"/>
    </linearGradient>
    <filter id="blur90" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="90"/>
    </filter>
    <filter id="logoShadow" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="10" stdDeviation="16" flood-color="#000000" flood-opacity="0.42"/>
    </filter>
    <filter id="titleShadow" x="-20%" y="-40%" width="140%" height="180%">
      <feDropShadow dx="0" dy="10" stdDeviation="16" flood-color="#000000" flood-opacity="0.45"/>
    </filter>
    <pattern id="dots" width="28" height="28" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="1.1" fill="#b9d6ff" fill-opacity="0.08"/>
    </pattern>
  </defs>

  <rect width="1200" height="600" fill="url(#bg)"/>
  <rect width="1200" height="600" fill="url(#dots)"/>

  <!-- soft ambient aurora only, no shapes behind the logo -->
  <ellipse cx="200" cy="300" rx="360" ry="300" fill="#14b8a6" fill-opacity="0.22" filter="url(#blur90)"/>
  <ellipse cx="650" cy="250" rx="380" ry="260" fill="#3b82f6" fill-opacity="0.18" filter="url(#blur90)"/>
  <ellipse cx="1040" cy="390" rx="330" ry="280" fill="#8b5cf6" fill-opacity="0.20" filter="url(#blur90)"/>

  <!-- logo + wordmark, horizontally and vertically centered as one group -->
  <image x="78" y="172" width="256" height="256" xlink:href="{logo}" filter="url(#logoShadow)"/>
  <text x="388" y="364" font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-size="178"
        font-weight="800" letter-spacing="-4" fill="url(#brand)" filter="url(#titleShadow)">Allotrope</text>
</svg>
"""


def avatar_svg() -> str:
    logo = data_uri(LOGO)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     width="512" height="512" viewBox="0 0 512 512">
  <defs>
    <radialGradient id="abg" cx="35%" cy="28%" r="90%">
      <stop offset="0" stop-color="#123544"/>
      <stop offset="0.45" stop-color="#0a1524"/>
      <stop offset="1" stop-color="#070b12"/>
    </radialGradient>
    <filter id="ab" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="48"/>
    </filter>
    <filter id="ash" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="8" stdDeviation="12" flood-color="#000000" flood-opacity="0.45"/>
    </filter>
  </defs>
  <rect width="512" height="512" fill="url(#abg)"/>
  <circle cx="130" cy="120" r="150" fill="#2dd4bf" fill-opacity="0.36" filter="url(#ab)"/>
  <circle cx="420" cy="420" r="170" fill="#6366f1" fill-opacity="0.38" filter="url(#ab)"/>
  <circle cx="256" cy="256" r="210" fill="#07121b" fill-opacity="0.50" stroke="#99f6e4" stroke-opacity="0.18" stroke-width="3"/>
  <image x="88" y="84" width="336" height="336" xlink:href="{logo}" filter="url(#ash)"/>
</svg>
"""


def main() -> None:
    if not shutil.which("rsvg-convert"):
        raise SystemExit("rsvg-convert is required (brew install librsvg)")
    if not LOGO.exists():
        raise SystemExit(f"logo not found: {LOGO}")

    for name, svg, size in (
        ("banner", banner_svg(), (1200, 600)),
        ("avatar", avatar_svg(), (512, 512)),
    ):
        svg_path = ASSETS / f"{name}.svg"
        png_path = ASSETS / f"{name}.png"
        svg_path.write_text(svg, encoding="utf-8")
        subprocess.run(
            [
                "rsvg-convert",
                "--width",
                str(size[0]),
                "--height",
                str(size[1]),
                "-o",
                str(png_path),
                str(svg_path),
            ],
            check=True,
        )
        print(f"wrote {png_path.relative_to(ROOT)} ({png_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
