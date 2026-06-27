"""Display drivers — present a rendered poster to the world.

`PreviewDisplay` is used on a Mac (writes/opens the PNG). `EinkDisplay` drives
the physical panel on the Pi. Both satisfy the `Display` protocol, so the
orchestrator neither knows nor cares which is in use.

The e-ink driver imports its hardware dependency lazily so this package imports
cleanly during development.
"""

from .preview import PreviewDisplay

__all__ = ["EinkDisplay", "PreviewDisplay"]


def __getattr__(name: str) -> object:
    if name == "EinkDisplay":
        from .eink import EinkDisplay

        return EinkDisplay
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
