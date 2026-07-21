"""Tests for caption text formatting."""

from __future__ import annotations

import pytest

from heard_today.renderer.text import to_sentence_case


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("European Robin", "European robin"),
        ("Blue Tit", "Blue tit"),
        ("Common Blackbird", "Common blackbird"),
        ("Long-tailed Tit", "Long-tailed tit"),
        ("Dunnock", "Dunnock"),  # single word unchanged
        ("", ""),  # empty unchanged
    ],
)
def test_sentence_case(given: str, expected: str) -> None:
    assert to_sentence_case(given) == expected
