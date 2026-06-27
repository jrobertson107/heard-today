"""Generate placeholder bird illustrations and a manifest.

These are NOT the real artwork — they are simple, transparent, hand-drawn-feeling
silhouettes so the pipeline renders an honest-looking poster on a Mac before the
curated wabi-sabi illustration library exists. Each is drawn with a muted,
consistent palette and a soft ink wash, isolated on a transparent background, in
keeping with the eventual art direction.

Run:  uv run python scripts/dev/generate_placeholder_assets.py

Replacing a placeholder with a real illustration is a drop-in: keep the filename
(or update manifest.json) and the rest of the system is unchanged.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

# (scientific, common, filename, palette body, palette accent)
_BIRDS = [
    ("Erithacus rubecula", "European Robin", "robin.png", (164, 96, 70), (196, 84, 58)),
    ("Cyanistes caeruleus", "Blue Tit", "blue_tit.png", (94, 116, 140), (212, 188, 96)),
    ("Aegithalos caudatus", "Long-tailed Tit", "long_tailed_tit.png", (150, 140, 134), (120, 96, 92)),
    ("Turdus merula", "Common Blackbird", "blackbird.png", (58, 54, 52), (196, 142, 60)),
    ("Parus major", "Great Tit", "great_tit.png", (108, 124, 96), (210, 196, 110)),
    ("Fringilla coelebs", "Common Chaffinch", "chaffinch.png", (150, 104, 92), (110, 120, 110)),
    ("Carduelis carduelis", "European Goldfinch", "goldfinch.png", (170, 140, 110), (198, 96, 70)),
    ("Prunella modularis", "Dunnock", "dunnock.png", (122, 112, 100), (90, 84, 78)),
    ("Troglodytes troglodytes", "Eurasian Wren", "wren.png", (142, 110, 80), (104, 80, 58)),
    ("Sitta europaea", "Eurasian Nuthatch", "nuthatch.png", (110, 124, 140), (180, 120, 96)),
]

_CANVAS = 600  # square working canvas; transparent margins trimmed at the end.


def _draw_bird(body: tuple[int, int, int], accent: tuple[int, int, int]) -> Image.Image:
    """Draw a simple, soft bird silhouette facing right.

    A rounded body, a head, a tail and a fine leg — enough to read clearly as a
    perched garden bird at poster scale, without pretending to be the real art.
    """
    img = Image.new("RGBA", (_CANVAS, _CANVAS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    cx, cy = _CANVAS // 2, _CANVAS // 2
    # Body: a plump ellipse.
    d.ellipse([cx - 150, cy - 110, cx + 110, cy + 150], fill=(*body, 255))
    # Head: a smaller circle up and to the right (facing right).
    d.ellipse([cx + 60, cy - 170, cx + 200, cy - 30], fill=(*body, 255))
    # Breast accent wash.
    d.ellipse([cx - 40, cy - 40, cx + 130, cy + 120], fill=(*accent, 170))
    # Tail: a soft wedge to the lower left.
    d.polygon(
        [(cx - 120, cy + 60), (cx - 260, cy + 150), (cx - 120, cy + 150)],
        fill=(*body, 255),
    )
    # Beak.
    d.polygon(
        [(cx + 195, cy - 110), (cx + 250, cy - 95), (cx + 195, cy - 80)],
        fill=(60, 52, 46, 255),
    )
    # Eye.
    d.ellipse([cx + 150, cy - 130, cx + 168, cy - 112], fill=(30, 26, 24, 255))
    # Leg + perch hint.
    d.line([(cx - 10, cy + 150), (cx - 10, cy + 215)], fill=(60, 52, 46, 230), width=6)
    d.line([(cx + 50, cy + 150), (cx + 50, cy + 215)], fill=(60, 52, 46, 230), width=6)

    return img.crop(img.getbbox() or (0, 0, _CANVAS, _CANVAS))


def main() -> None:
    out_dir = Path(__file__).resolve().parents[2] / "assets" / "birds"
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, list[dict[str, object]]] = {"birds": []}
    for scientific, common, filename, body, accent in _BIRDS:
        img = _draw_bird(body, accent)
        img.save(out_dir / filename)
        manifest["birds"].append(
            {
                "scientific_name": scientific,
                "common_name": common,
                "image": filename,
                "aspect_ratio": round(img.width / img.height, 4),
            }
        )

    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(_BIRDS)} placeholder illustrations + manifest to {out_dir}")


if __name__ == "__main__":
    main()
