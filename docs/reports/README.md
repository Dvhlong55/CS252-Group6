# W4 Project Report: LaTeX source

Report for CS252 Computational Thinking, Group 06: *Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time* (W4: Problem Definition, Initial CT Formulation, Planning to Do the Solution).

- **Compiled report:** [`main.pdf`](main.pdf)
- **AI usage declaration:** [`AI_Declaration.md`](AI_Declaration.md)
- **Slides:** [`../../presentation/`](../../presentation/)

## Structure

```text
reports/
├── main.tex                     # Entry point
├── General/                     # Preamble and settings (template)
├── Contents/
│   ├── 0. Frontpage.tex
│   ├── 1. well_defined_problem.tex          # Sec 1
│   ├── 2. input_output_metrics.tex          # Sec 2
│   ├── 3. initial_ct_formulation.tex        # Sec 3 (4 CT pillars)
│   ├── 4. planning_solution.tex             # Sec 4 wrapper
│   ├── traffic-signal-delay-section.tex     # Sec 4.1
│   ├── graph-routing-section.tex            # Sec 4.2
│   ├── multi-source-override-section.tex    # Sec 4.3
│   └── ct-iteration-section.tex             # Sec 4.4
├── ref/References.bib           # Bibliography (unsrt style)
├── Figures/, asset/             # Logos and template images
└── Appendix/
```

## Build

```sh
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

Requires a TeX Live / MiKTeX installation with `vntex` (Vietnamese names) and `fontawesome`. On Overleaf, upload this folder and compile `main.tex`.

## Template

Based on the FIT@VNUHCM-US LaTeX report template by Tran Ly Nhat Hao (MIT License, see [`LICENSE`](LICENSE)).
