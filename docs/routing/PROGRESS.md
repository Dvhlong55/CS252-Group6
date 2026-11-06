# M2/M8 progress

Strict sequence; each task starts only after the preceding gate passes. Acceptance
tests are written and run red before implementation. Commit hashes are recorded
by the next task to avoid self-referential commit hashes.

| Step | Task / owned output | Status | Commit | Gate |
|---|---|---|---|---|
| 1 | T0 reconnaissance and plan | COMPLETE | f28450c | branch + three docs present |
| 2 | T1 types, YAML config, stubs | COMPLETE | 32bce7c | 5 tests PASS; ruff + mypy PASS |
| 3 | T3 deterministic fixtures | COMPLETE | 954d0ed | 9 tests PASS; network guard proven; ruff/mypy PASS |
| 4 | T4 heap Dijkstra/A* | COMPLETE | 03eed1b | 18 tests incl. 300 examples PASS; search 98%, overall 95.67%; ruff/mypy PASS |
| 5 | T5 costs and adapters | COMPLETE | af9a132 | 32 tests PASS; costs 97%, overall 95.80%; ruff/mypy PASS |
| 6 | T2 OSM build and cache | COMPLETE | 76336ad | 39 tests PASS; real G-B 15893/35813, fixture 220 nodes; offline load 2.63 s; 91.60%; ruff/mypy PASS |
| 7 | T6 verifier and alternatives | COMPLETE | 5c8784e | 44 tests PASS; 93.28% overall; search 98%, costs 97%; ruff/mypy PASS |
| 8 | T7 facade, CLI, integration | COMPLETE | 438cf45 | 64 tests PASS; 93%+ coverage; real fixture flood case; offline full CLI PASS; ruff/mypy PASS |
| 9 | T8 regression, performance, safety | COMPLETE | ac48ad1 | 69 PASS; 94.08%; search 98%, costs 97%; 500 cases/0 violations; latency/load/RSS gates PASS |
| 10 | T9 benchmark evidence | COMPLETE | d06d7f3 | 72 tests PASS; harness 44.72 s; 900 trip rows; seed reproducibility PASS; I1–I4 equal costs; 1000 uncertainty draws |
| 11 | T10 report, defense, declaration | COMPLETE | 5bafa43 | 73 tests PASS; 94.24%; both Mermaid diagrams rendered and visually checked; offline scooter/SUV demo PASS |
| 12 | T11 adversarial audit | COMPLETE | 2b63faf; fixes df0b29f | Fresh env: 88 PASS; 94.52%; all technical audit items PASS; release proof finalized in T12 |
| 13 | T12 push and PR | COMPLETE (authorized fallback) | 0bc5a78; release record follows | Remote SHA verified; PR rejected because demo absent; full PR_BODY.md pushed; no merge |

## Strict M2/M8 correction run — 1–2 November 2026 ICT

The T0–T12 table above describes the earlier delivery. The later correction
run starts at 505fdf7 and has its own evidence and shipping status below.

| Step | Status | Commit / evidence |
|---|---|---|
| Baseline and round0 | COMPLETE | 2c06742; fresh baseline gate; 43/100 |
| F1 boundary/access | PARTIAL: external road/water data unavailable | 245615f,d26e4e3; validated GADM polygon and access-tag fix; missing Thanh Đa roads disclosed |
| F2/F3 honest independent evaluation | COMPLETE | 34e0c40,5d0651d,2bddae8; truth frozen separately before results |
| F4 graph-access comparison | COMPLETE | 4aa599b,5b8daf5,304e71a; 600 independent building centroids replace the archived proxy |
| F5/F6 dynamic I1 and FIFO TD | COMPLETE | 64e1f98,1d55b36; changing-query controls, temporal safety and performance |
| F7–F10 report and defense | COMPLETE; human review pending | 21d3254,e791ea0,ce2aced,ed8d6d6; report, diagrams, slides, PR body and offline demos |
| Round1 and follow-up | COMPLETE | d320686,5b8daf5,304e71a; 89/100 then component analysis, controlled replays and independent origins |
| Final technical gate | PASS | evidence/final_buildings_gate.txt; 117 tests, 93.425% coverage; both 500-case safety sweeps at zero violations |
| Round2 | COMPLETE; score stop rule met | evidence/SELF_GRADE_round2.md; 96/100, all C2/C4≥70%, no penalties; evidence/round2_audit.json |
| Correction-run push / PR | COMPLETE: authorized PR-body fallback | a274328 pushed and remote SHA verified; demo absent; evidence/strict_release_2026-11-02.md; PR_BODY.md ready for demo only |

Final rubric scores: C1=5/5, C2=35/35, C3=9/10, C4=37.5/40, C5=9.5/10.
The score is an AI self-audit, not proof of human review or real-world safety.
See [remaining gaps](evidence/REMAINING_GAPS.md) and [correction log](FIX_LOG.md).

## Round3 fresh-road delivery — 2 November 2026 ICT

- Payload `f09036e81303471d9f80eb0c4b0d9dd9652dc8e0` pushed to
  `origin/feat/osm-routing`; remote SHA verified on 2 November 2026.
- Nineteen retained official OSM responses close the stale far-east Thanh Đa
  footprint gap. G-A/G-B road coverage is 95.697134%/97.369653%; residual roads
  and independent river-water validation remain in the linked remaining gaps.
- Saved full gate PASS: 121 tests and 93.425239% coverage. Final documentation,
  demo and KPI checks: 10 passed; subsequent CSV LF normalization preserves all
  7,354 rows and passes writer reproduction and lint checks.
- Only rubric lines 1.2/3.5/4.2/4.7 were reassessed: 13/13.5, unchanged.
  Round2's full score above remains historical. Human review pending.
- `origin/demo` remains absent; PR skipped under the authorized fallback.
  [PR body](PR_BODY.md) is ready for feature→demo only.
- See [round3 release evidence](evidence/round3_release_2026-11-02.md) for
  shipping verification and preserved hashes. No graph or benchmark was rerun
  during final delivery.

## FABDEM elevation extension — 3 November 2026 ICT

- Acquired official FABDEM V1-2 tile N10E106 and retained a native-grid pilot
  crop, source fingerprints and license. Added offline along-edge minima.
- Enriched graphs and M5 RoadInput exports are in `data/graphs/elevation/`:
  G-B 21,809 estimated / 119 missing; G-A 6,893 estimated / 86 missing.
  Missing road heights are tagged bridge/tunnel structures, not fabricated zeros.
- [Integration and limitations](ELEVATION.md): EGM2008 terrain estimates;
  gauge-datum conversion and local accuracy remain unvalidated.
- [Targeted checks](evidence/elevation_checks_2026-11-03.md): 56 tests pass;
  lint/format/types and the teammate's current RoadInput validator pass.
  Human review pending. No historical KPI or self-grade has been revised.
- Fresh remote inspection now finds `demo` at `878a5c6`; the earlier notes
  about its absence above describe their historical delivery dates.
