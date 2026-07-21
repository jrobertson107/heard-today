"""Rebuild ``assets/birds/manifest.json`` from the image files on disk.

Run this after adding or replacing bird illustrations. It measures each image's
true aspect ratio (from its opaque content) so the composer never stretches a
bird, and preserves the common/scientific names already recorded for known
filenames.

Usage:
    uv run python scripts/dev/refresh_manifest.py

Any PNG in ``assets/birds/`` that the script doesn't already know the names for
is reported so you can fill in its common/scientific name.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

# Known filename -> (scientific, common). Extend this if you add new birds.
_KNOWN: dict[str, tuple[str, str]] = {
    "robin.png": ("Erithacus rubecula", "European Robin"),
    "blue_tit.png": ("Cyanistes caeruleus", "Blue Tit"),
    "long_tailed_tit.png": ("Aegithalos caudatus", "Long-tailed Tit"),
    "blackbird.png": ("Turdus merula", "Common Blackbird"),
    "great_tit.png": ("Parus major", "Great Tit"),
    "chaffinch.png": ("Fringilla coelebs", "Common Chaffinch"),
    "goldfinch.png": ("Carduelis carduelis", "European Goldfinch"),
    "dunnock.png": ("Prunella modularis", "Dunnock"),
    "wren.png": ("Troglodytes troglodytes", "Eurasian Wren"),
    "nuthatch.png": ("Sitta europaea", "Eurasian Nuthatch"),
    # Added: common North London garden birds (scientific names match BirdNET).
    "common_wood_pigeon.png": ("Columba palumbus", "Common Wood-Pigeon"),
    "eurasian_magpie.png": ("Pica pica", "Eurasian Magpie"),
    "carrion_crow.png": ("Corvus corone", "Carrion Crow"),
    "eurasian_jackdaw.png": ("Corvus monedula", "Eurasian Jackdaw"),
    "european_greenfinch.png": ("Chloris chloris", "European Greenfinch"),
    "european_starling.png": ("Sturnus vulgaris", "European Starling"),
    "great_spotted_woodpecker.png": ("Dendrocopos major", "Great Spotted Woodpecker"),
    "house_sparrow.png": ("Passer domesticus", "House Sparrow"),
    "rose_ringed_parakeet.png": ("Psittacula krameri", "Rose-ringed Parakeet"),
}


def _opaque_aspect_ratio(path: Path) -> float:
    """Width / height of the image's opaque content (ignores transparent margin)."""
    with Image.open(path) as img:
        img = img.convert("RGBA")
        bbox = img.getbbox()  # bounds of non-zero (non-transparent) pixels
        if bbox is None:
            return round(img.width / img.height, 4)
        left, top, right, bottom = bbox
        return round((right - left) / (bottom - top), 4)


def main() -> None:
    birds_dir = Path(__file__).resolve().parents[2] / "assets" / "birds"
    entries = []
    unknown = []

    for png in sorted(birds_dir.glob("*.png")):
        names = _KNOWN.get(png.name)
        if names is None:
            unknown.append(png.name)
            continue
        scientific, common = names
        entries.append(
            {
                "scientific_name": scientific,
                "common_name": common,
                "image": png.name,
                "aspect_ratio": _opaque_aspect_ratio(png),
            }
        )

    (birds_dir / "manifest.json").write_text(
        json.dumps({"birds": entries}, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote manifest with {len(entries)} birds.")
    for e in entries:
        print(f"  {e['image']:22s} aspect {e['aspect_ratio']}  ({e['common_name']})")
    if unknown:
        print("\nUnknown files (add them to _KNOWN in this script):")
        for name in unknown:
            print(f"  {name}")


if __name__ == "__main__":
    main()
