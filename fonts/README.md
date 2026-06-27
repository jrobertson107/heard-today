# Fonts

The renderers look for two optional typefaces here:

- `title.ttf` — the masthead *Today* (an elegant italic serif works beautifully).
- `caption.ttf` — the eyebrow "HEARD" and the species list.

These are **optional**. If a file is absent, the renderers fall back to a system
serif (Georgia) and then to a built-in font, so the poster always renders. Drop
in licensed `.ttf` files with these names to upgrade the typography to match the
editorial-print art direction.

Choose fonts whose licence permits embedding (the HTML renderer inlines them as
data URIs). They are intentionally left out of the repository to avoid shipping
licensed binaries.
