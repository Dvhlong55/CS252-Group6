# Lab04 submission - Nguyễn Thái Bảo

Student 25125051, CS252 Group 06, CSC10014 Computational Thinking, HCMUS APCS.

The package contains the existing M2/M8 feature and a forward-developed, separate Route Demo Viewer. All new submission prose is English. Original source documentation and prompt copies preserve their original language and provenance.

Assigned task: 878a5c6 (feat/osm-routing → demo)

## Five required submission items

| Item | Start here |
|---|---|
| 1. Source code | [FEATURE_SCOPE.md](01_source_code/FEATURE_SCOPE.md), [manifest](01_source_code/feature_files.txt), [source_snapshot.zip](01_source_code/source_snapshot.zip), [viewer](01_source_code/route_demo_viewer/README.md) |
| 2. Screenshots | [SCREENSHOTS.md](02_screenshots/SCREENSHOTS.md), S01-S08 PNGs in `02_screenshots/` |
| 3. Development report | [Markdown](03_development_report/Lab04_Report_25125051.md), [PDF](03_development_report/Lab04_Report_25125051.pdf), Mermaid sources/images and Spec Kit artifacts under `03_development_report/` |
| 4. Git commit logs | [LOG_INFO.md](04_git_logs/LOG_INFO.md), six exported log files in `04_git_logs/` |
| 5. AI usage declaration | [Markdown](05_ai_declaration/AI_Usage_Declaration_Lab04_25125051.md), [PDF](05_ai_declaration/AI_Usage_Declaration_Lab04_25125051.pdf) |

## Current acceptance status

All R1–R16 PASS in the refreshed submission verification. The historical scope audit was reconciled with the six evidenced FABDEM/declaration paths in commit `d686502`, preserving the original executable gate checks and thresholds. The optional bridge/tunnel phase is OFF for this deadline-bound follow-up. [Fix history](../../docs/routing/FIX_LOG.md#lab04-r2-scope-reconciliation---6-november-2026) [Resolved record](BLOCKERS.md) [Verification results](VERIFICATION_REPORT.md)

## Run the feature

From a clone of `https://github.com/Dvhlong55/CS252-Group6`, check out `docs/lab04-25125051`. The source snapshot is a `git archive` of all listed feature paths. Extract it into an empty repository-shaped directory to run the ordinary offline app. The strict benchmark includes historical replay controls, which require the full Git history available in the clone. The archived path layout places source, cached data and this viewer where the normal entry points expect them.

```bash
python3.11 -m venv .cache/lab04/venv
.cache/lab04/venv/bin/python -m pip install -r requirements.txt -e .
.cache/lab04/venv/bin/python -m pip install -r lab04/25125051_Lab04/01_source_code/route_demo_viewer/requirements-viewer.txt
.cache/lab04/venv/bin/python -m streamlit run lab04/25125051_Lab04/01_source_code/route_demo_viewer/app.py --server.headless=true --server.port=8504 --browser.gatherUsageStats=false
```

Open `http://localhost:8504`. Scenario controls change synthetic flood/closure inputs on real cached roads. The viewer README gives exact CLI, browser capture and test commands. Runtime routing and the map operate offline after dependency installation.

The resumable run record is [STATE.md](STATE.md).

## Verify and rebuild

```bash
.cache/lab04/venv/bin/python -m pip install markdown pymupdf
.cache/lab04/venv/bin/python lab04/25125051_Lab04/03_development_report/evidence/run_r2_gate.py
.cache/lab04/venv/bin/python lab04/25125051_Lab04/verify_submission.py
.cache/lab04/venv/bin/python lab04/25125051_Lab04/03_development_report/evidence/render_documents.py
.cache/lab04/venv/bin/python lab04/25125051_Lab04/03_development_report/evidence/build_package.py source
.cache/lab04/venv/bin/python lab04/25125051_Lab04/03_development_report/evidence/build_package.py logs
.cache/lab04/venv/bin/python lab04/25125051_Lab04/03_development_report/evidence/build_package.py zip
```

The verifier exits nonzero for any failed R-row, reruns viewer tests and checks the current remote branch. A successful checker invocation requires a clone with the recorded history, installed dependencies and the final ZIP under `dist/`. PDF rendering uses Python Markdown and Chromium after the Pandoc attempt produced an oversized-float warning. Install Chromium with `python -m playwright install chromium`. The report documents exact routing commands and their evidence locations.

The source archive preserves OSM/FABDEM provenance and licenses. An upstream vendor README contact line is omitted from the archive inventory to satisfy the request's personal-email exclusion, with the original retained in the repository. See the scope document for the exclusion and file-by-file authorship/LOC history.

## Human completion

Student review and signature completed 06/11/2026 (see declaration §3): Bảo ticked the review checklist, signed and dated the AI declaration and added his own statement to report §10. The remaining step is to upload the ZIP to the course submission page before 23:59 ICT. The package never supplies a signature on his behalf.

The routing-gate helper reproduces the established detached feature checkout, overlays the committed reconciliation files and records hashes. The historical scope covers the routing increment. The submission checker separately verifies the Lab04 package and pins the gate to the exact authorized fix. Earlier gate output is retained in `03_development_report/evidence/final_routing_gate_before_r2_fix.txt`.
