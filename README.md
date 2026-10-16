# CS252 - Computational Thinking | Group 06

> **Course:** CS252 - Computational Thinking (Academic Year 2026 - 2027)  
> **Institution:** Faculty of Information Technology, VNUHCM - University of Science (HCMUS)  
> **Course Instructor:** Nguyen Tuan Nam, Ph.D.  
> **Teaching Assistants:** Mai Anh Tuan, M.Sc. | Ho Tuan Thanh, M.Sc.  

---

## 👥 Team Roster

| No. | Student ID | Full Name | GitHub Username | Primary Role |
| :---: | :---: | :--- | :--- | :--- |
| 1 | **25125024** | **Do Viet Hoang Long** | `@Dvhlong55` | Team Leader / System Architect |
| 2 | **25125041** | **Pham Tien Dung** | `@dogsidtp` | Core Logic / Graph Routing Dev |
| 3 | **25125051** | **Nguyen Thai Bao** | `@ntbaoheyhey` | Algorithmic & Elevation Engine Dev |
| 4 | **25125090** | **Dang Thanh Toan** | `@Risa4224` | Research & Technical Writing Lead |
| 5 | **25125070** | **Le Quang Nguyen Phuc** | `@PureMisery` | NLP & Community Report Extraction Lead |
| 6 | **25125010** | **Pham Trung Duy** | `@PTDuy3107` | QA / Testing & Routing Benchmarking |
| 7 | **25125091** | **Tran Duc Toan** | `@Toan-Tran-lab` | Presenter & UI/Integration Dev |

---

## 🎯 Project Overview

- **Project Title:** Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time

---

## 📁 Repository Structure

The repository follows the course reference layered architecture:

```text
CS252-Group6/
├── docs/                           # Documentation, technical reports, and governance
│   ├── reports/                    # Milestone engineering reports (PDF & Markdown)
│   ├── architecture/               # System diagrams, component flows, and representations
│   ├── failure_and_risk/           # Threat models, risk catalogues, and safety guardrails
│   ├── logbooks/                   # Meeting minutes, sprint task allocation, and progress notes
│   └── Team_Contract.md            # Working agreement and operational policies (Ex 2)
│
├── src/                            # System source code
│   ├── input_understanding/        # Request parsing, entity extraction, and constraint validation
│   ├── core_logic/                 # Deterministic routing, graph/heuristic engines, state management
│   ├── capability_layer/           # LLM agent integration, synthesis, and external adapters
│   ├── validation_safety/          # Sandbox execution, verification, and boundary defenses
│   └── main.py                     # System entry point
│
├── tests/                          # Testing and empirical evaluation suite
│   ├── benchmark/                  # Curated benchmark datasets and edge-case suites
│   ├── test_suite/                 # Automated unit and integration tests (pytest)
│   └── evaluation_results/         # Quantitative baseline vs. improved results
│
├── presentation/                   # Slide decks for lab checkpoints and final demo
├── .gitignore                      # Python environment ignore configuration
├── requirements.txt                # System dependencies
└── README.md                       # Project overview and orientation