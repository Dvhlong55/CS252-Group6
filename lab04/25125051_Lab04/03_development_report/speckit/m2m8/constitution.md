> Reconstructed retrospectively on 2026-11-06 from the archived build/fix/Thanh Đa prompts, git history, docs/routing/PROGRESS.md, docs/routing/DECISIONS.md and docs/routing/ELEVATION.md.

# M2/M8 constitution reconstructed from recorded constraints

## Principles
- Retain directed keyed OSM edges, reproducible caches and explicit acquisition provenance.
- Keep routing deterministic for fixed inputs and separate telemetry from route serialization.
- Reject impassable edges with infinity and verify every accepted route independently.
- Preserve agreed vehicle clearance contracts, golden routes and frozen truth parameters.
- Separate measured laptop runtime, simulated travel outcomes and field-validation claims.
- Leave human comprehension and signatures pending.

## Historical anchors
Contracts and configuration arrived in `32bce7c`, search in `03eed1b`, the verifier in `5c8784e`, malformed-input corrections in `df0b29f`, and FIFO forecasting in `1d55b36`. Terrain export followed in `08338a9` and vendored text normalization in `dcabf06`.

## Status
This document describes the earlier implementation. The original prompts and commits supply the contemporaneous record.
