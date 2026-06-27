# Decision records

Short notes on the choices that shaped the project. The north star throughout:
*prefer whichever option best preserves the illusion that this is simply a
beautiful framed print quietly observing the garden.*

## 1. Compose from a curated illustration library, not AI-per-hour

**Decision.** Posters are composed from a library of transparent bird
illustrations, each drawn once in a consistent Japanese wabi-sabi style.

**Why.** Generating an AI image every hour would be expensive, slow,
inconsistent in art direction, hard to cache, and would require internet. A
fixed library gives zero ongoing cost, perfectly consistent art, deterministic
and fast rendering, and full offline operation. Adding a bird is a data change
(`assets/birds/manifest.json`), not a code change.

## 2. HTML/CSS → headless Chromium as the primary renderer

**Decision.** The poster is laid out in HTML/CSS and rendered to PNG via
Playwright's headless Chromium.

**Why.** A real layout/typography engine gives the editorial-print fidelity the
brief demands far more easily than hand-drawing text. The page is fully
self-contained (assets and fonts inlined as data URIs), so it renders offline
with no network requests.

**Mitigation.** A second renderer, `PillowRenderer`, satisfies the same protocol
without a browser. The factory prefers Playwright and falls back to Pillow when
the optional `render` extra is absent — so the system always shows a poster,
even on a minimal install or offline build machine.

## 3. Local inference; no audio leaves the device

**Decision.** BirdNET runs on the Pi; only confirmed detections (species,
confidence, time) are stored. No raw audio is retained unless debugging is
explicitly enabled.

**Why.** Privacy, no bandwidth, offline operation, lower cost, no recurring
inference fees. Crucially this is enforced *structurally*: the `Detection`
domain value has nowhere to put audio, and the SQLite schema is a single
explicit table you can read to confirm it.

## 4. Hourly refresh, on the hour

**Decision.** The poster redraws once per hour and at no other time.

**Why.** It reduces power, reduces e-ink wear, and makes each change feel
meaningful rather than reactive. The cadence *is* the product. A simple
sleep-until-the-next-hour loop (`scheduler.py`) keeps this obvious in the code;
a failed refresh leaves the previous poster untouched and tries again next hour.

## 5. Deterministic composition

**Decision.** The composer is a pure function of the detections and a seed.

**Why.** Reproducibility makes the hourly render cacheable and the layout
testable, and removes any per-run surprise. The seed is folded together with a
stable fingerprint of the species set, so a different cast of birds yields a
visibly different arrangement while the *same* cast is always identical.

## 6. Strong typing, protocols, and a single composition root

**Decision.** Strict mypy, `Protocol`-based seams, and all wiring in
`factory.py`. Config is immutable and read from the environment in exactly one
place.

**Why.** The brief asks for an open-source *product*, not a weekend experiment:
maintainable over clever, every component replaceable in isolation. Protocols
(structural typing) let implementations fit a shape without importing a shared
base, and a single composition root means swapping the detector or display is a
one-line change.

## Open questions (need the hardware)

- Exact e-ink panel model, resolution, and colour saturation tuning
  (`display/eink.py` is a documented stub).
- Microphone capture parameters: chunk length, sample rate, gain
  (`audio/birdnet.py` is a documented stub).
- Whether to letterbox or gently crop the poster to the panel's native aspect.
