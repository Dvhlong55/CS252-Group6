# System Constitution: Module M4 (LLM Hazard Parser) & M6 (Dynamic Delta Overlay)

## Invariant 1: Decoupling and Zero Graph Mutation
The static OpenStreetMap directed graph (`nx.MultiDiGraph`) represents physical road infrastructure and must remain completely immutable during routing operations. Hazard states, flood submergence, and road closures must NEVER mutate node/edge dictionaries in the static graph. All dynamic state is maintained exclusively in the Layer 3 Ephemeral Delta Overlay.

## Invariant 2: O(1) Concurrent Lookup Performance
The Delta Overlay hash table must guarantee sub-5-microsecond ($< 5\mu\text{s}$) concurrent read access per edge probe. Route search algorithms (Dijkstra, A*) must not experience performance regressions when querying edge penalties.

## Invariant 3: First-In-First-Out (FIFO) Monotonicity & Snapshot Isolation
Because natural flood recession causes edge travel costs to decrease over time ($c(e, t_2) < c(e, t_1)$ for $t_2 > t_1$), dynamic time-dependent graph search can violate the FIFO property, rendering standard Dijkstra Dijkstra non-optimal. To strictly preserve FIFO correctness:
1. Shortest path search must operate over an immutable **Departure Snapshot Overlay** (`create_snapshot_overlay(t0)`), fixing effective edge costs at departure time $t_0$ ($\lambda = 0$).
2. Independent arrival-time verification rechecks candidate paths at simulated arrival without violating search optimality.

## Invariant 4: Name-Guided Disambiguation Priority
Physical GPS proximity alone is insufficient in dense urban topologies. When an unstructured report specifies an arterial road (e.g., "Nguyễn Hữu Cảnh"), adjacent service roads and narrow alleys (e.g., "Hẻm 48 Nguyễn Hữu Cảnh") must receive a $-25$m penalty, while edges matching the exact canonical name receive a $+60$m effective distance bonus.

## Invariant 5: Environmental Safety Hold Precedence
Physical flood recession models must be subordinate to real-time hydrological truth. When municipal telemetry indicates river stages at or above Warning Level 3 ($\ge 1.60$m at Phú An station) or radar rainfall rates $\ge 15.0$ mm/h, exponential decay is automatically suspended ($\lambda = 0$). Peak flood levels are held constant until the environmental surge subsides.

## Invariant 6: Strict Unit Standardization
All water depths and elevation metrics throughout the codebase must be represented strictly as floating-point metres (`float`, metres). The use of centimetres (`cm`) or integer representations within core data structures is strictly prohibited.
