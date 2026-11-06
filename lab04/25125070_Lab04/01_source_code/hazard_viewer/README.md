# Hazard Viewer (Module M4 & M6)

A standalone demonstration and inspection tool for the SmartRoute Hazard Parser and In-Memory Delta Overlay.

## Overview
Allows operators and students to test raw Vietnamese traffic texts, observe few-shot/LUT depth extractions, verify spatio-temporal consensus clustering, and view the live state of the In-Memory Delta Overlay.

## Running the Viewer
Run preset simulation:
```bash
python -m lab04.25125070_Lab04.01_source_code.hazard_viewer.app --demo
```

Run custom input:
```bash
python -m lab04.25125070_Lab04.01_source_code.hazard_viewer.app --text "Nguyễn Hữu Cảnh ngập lút bánh xe đoạn The Manor"
```

## Running Tests
```bash
python -m pytest lab04/25125070_Lab04/01_source_code/hazard_viewer/tests -v
```
