# Architecture

Heard Today is a pipeline of small, independent components. Each is hidden
behind a `Protocol` (see `src/heard_today/interfaces.py`) so it can be replaced
without touching the others — which is what lets the same code run with fake
parts on a Mac and real hardware on a Raspberry Pi.

```
                 continuous                         once per hour
   ┌────────────────────────────┐        ┌──────────────────────────────────┐
   │  Detector  →  DetectionStore│        │ DetectionStore → Composer →       │
   │  (BirdNET / replay) (SQLite)│        │   Renderer → Display              │
   └────────────────────────────┘        └──────────────────────────────────┘
            listener.py                              pipeline.py + scheduler.py
```

There are two long-running concerns, deliberately decoupled:

1. **Listening** (`listener.py`) — drains a `Detector` and writes every
   confirmed detection to the `DetectionStore`. Runs all day.
2. **Refreshing** (`pipeline.py`, driven by `scheduler.py`) — once an hour,
   reads the last 24 h of detections, composes a poster, renders it, and shows
   it. Only ever *reads* detections.

Because these never share state beyond the database, the microphone can be
unplugged and the poster still refreshes (showing whatever was last heard), and
the display can be off and detections still accumulate.

## The seams (protocols)

| Protocol         | Real (Pi)              | Development (Mac)      |
| ---------------- | ---------------------- | --------------------- |
| `Detector`       | `BirdNetDetector`      | `ReplayDetector`      |
| `DetectionStore` | `SqliteDetectionStore` | (same)                |
| `Composer`       | `OrganicComposer`      | (same)                |
| `Renderer`       | `PlaywrightRenderer`   | `PlaywrightRenderer` / `PillowRenderer` |
| `Display`        | `EinkDisplay`          | `PreviewDisplay`      |

All construction happens in one place — `factory.py`, the composition root.
Nothing else chooses concrete implementations, and nothing else reads
environment variables (that is `config.py`'s sole job).

## Data flow & determinism

A `Composition` (see `domain.py`) is the complete, serialisable description of
one poster: which birds, how large, where, in what order, plus the caption. The
**composer decides what the poster is**; the **renderer decides how it is
drawn**. The composer never thinks in pixels — placements are normalised to the
[0, 1] illustration area — so the same composition renders identically at
preview size and at full A3.

Composition is **deterministic**: the same detections (and the same configured
seed) always produce the same poster. That is what makes the hourly render
fast, cacheable, reproducible in tests, and offline.

## Privacy by structure

The `Detection` value carries only species, confidence, and a timestamp. There
is nowhere in the model to put audio. The SQLite schema (one table, explicit
SQL) makes this auditable at a glance. Raw audio is only ever written to disk if
`AudioConfig.retain_audio_for_debug` is explicitly enabled, and that is the
single, documented exception.

## What the owner sees

Only artwork, the fixed title (*Heard / Today*), and species names. No numbers,
counts, percentages, or graphs — abundance is expressed through composition
(most-heard bird largest). This is a hard rule, not a default: frequency is
allowed to influence the art only as *size*, never as text.
