"""Text formatting shared by the renderers.

Kept separate so both the HTML and Pillow renderers format captions
identically, and so the rule is unit-testable in isolation.
"""

from __future__ import annotations


def to_sentence_case(name: str) -> str:
    """Format a species name in sentence case: 'European Robin' -> 'European robin'.

    Only the first word keeps its capital; the rest are lowercased. Names are
    already trimmed by the domain, so this is a pure presentation transform.
    An empty string is returned unchanged.
    """
    if not name:
        return name
    first, _, rest = name.partition(" ")
    return first if not rest else f"{first} {rest.lower()}"
