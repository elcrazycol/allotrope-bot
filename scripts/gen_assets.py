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
      <stop offset="0.55" stop-color="#0a1220"/>
      <stop offset="1" stop-color="#0d1022"/>
    </linearGradient>
    <linearGradient id="brand" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#5eead4"/>
      <stop offset="0.34" stop-color="#38bdf8"/>
      <stop offset="0.68" stop-color="#818cf8"/>
      <stop offset="1" stop-color="#c084fc"/>
    </linearGradient>
    <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#5eead4" stop-opacity="0.35"/>
      <stop offset="0.5" stop-color="#3b82f6" stop-opacity="0.12"/>
      <stop offset="1" stop-color="#a78bfa" stop-opacity="0.28"/>
    </linearGradient>
    <filter id="blur80" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="80"/>
    </filter>
    <filter id="blur34" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="34"/>
    </filter>
    <filter id="titleShadow" x="-20%" y="-40%" width="140%" height="180%">
      <feDropShadow dx="0" dy="10" stdDeviation="16" flood-color="#000000" flood-opacity="0.45"/>
    </filter>
    <pattern id="dots" width="28" height="28" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="1.1" fill="#b9d6ff" fill-opacity="0.10"/>
    </pattern>
  </defs>

  <rect width="1200" height="600" rx="0" fill="url(#bg)"/>
  <rect width="1200" height="600" fill="url(#dots)"/>

  <!-- ambient aurora -->
  <ellipse cx="155" cy="305" rx="300" ry="250" fill="#14b8a6" fill-opacity="0.28" filter="url(#blur80)"/>
  <ellipse cx="690" cy="210" rx="360" ry="220" fill="#3b82f6" fill-opacity="0.22" filter="url(#blur80)"/>
  <ellipse cx="1040" cy="440" rx="290" ry="220" fill="#8b5cf6" fill-opacity="0.24" filter="url(#blur80)"/>

  <rect x="22" y="22" width="1156" height="556" rx="38" fill="none" stroke="url(#edge)" stroke-width="2"/>

  <!-- logo -->
  <circle cx="170" cy="300" r="130" fill="#5eead4" fill-opacity="0.16" filter="url(#blur34)"/>
  <circle cx="170" cy="300" r="128" fill="#07121b" fill-opacity="0.78" stroke="#99f6e4" stroke-opacity="0.20" stroke-width="2"/>
  <image x="62" y="192" width="216" height="216" xlink:href="{logo}"/>

  <!-- copy -->
  <text x="322" y="202" font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-size="19"
        font-weight="700" letter-spacing="5.5" fill="#7dd3fc">ЛИЧНЫЙ VPN-СЕРВЕР</text>

  <text x="312" y="352" font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-size="154"
        font-weight="800" letter-spacing="-3" fill="url(#brand)" filter="url(#titleShadow)">Allotrope</text>

  <text x="322" y="414" font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-size="24"
        font-weight="500" fill="#c7d5e8">Устойчивый к DPI туннель для твоих серверов</text>

  <!-- feature chips -->
  <g font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-size="18" font-weight="700" fill="#dbeafe">
    <rect x="322" y="460" width="128" height="44" rx="22" fill="#ffffff" fill-opacity="0.055" stroke="#7dd3fc" stroke-opacity="0.28"/>
    <text x="386" y="488" text-anchor="middle">TLS/WS</text>

    <rect x="464" y="460" width="158" height="44" rx="22" fill="#ffffff" fill-opacity="0.055" stroke="#7dd3fc" stroke-opacity="0.28"/>
    <text x="543" y="488" text-anchor="middle">DTLS-SRTP</text>

    <rect x="636" y="460" width="310" height="44" rx="22" fill="#ffffff" fill-opacity="0.055" stroke="#c4b5fd" stroke-opacity="0.26"/>
    <text x="791" y="488" text-anchor="middle">Android · macOS · Windows</text>
  </g>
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
