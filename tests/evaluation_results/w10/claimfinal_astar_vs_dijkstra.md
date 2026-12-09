# ClaimFinal Benchmark: A* + Heuristic vs. Dijkstra (Binh Thanh Graph)

- **Graph:** Binh Thanh motorbike graph (`9,654` nodes, `21,928` directed edges)
- **Workload:** 50 seeded OD pairs (`seed=42`), vehicle=`SCOOTER_AUTO`, departure=`17:30 ICT`

| Algorithm | Mean Nodes Expanded | Mean Edges Evaluated | Edge Reduction | Median (p50 ms) | Slowest 5% (p95 ms) | Max ETA Diff vs Dijkstra |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| I2: Dijkstra (early stop) | 4,739.0 (-0.0%) | 5,687.3 | -0.0% | 70.42 ms | 117.98 ms | 0.000000 s |
| I3: A* + Heuristic (time-dependent) | 3,956.7 (-16.5%) | 4,784.3 | -15.9% | 66.44 ms | 137.80 ms | 0.000000 s |
| I4: A* + Heuristic + Precomputed D_base | 3,956.6 (-16.5%) | 4,784.1 | -15.9% | 67.21 ms | 137.72 ms | 14.195235 s |
