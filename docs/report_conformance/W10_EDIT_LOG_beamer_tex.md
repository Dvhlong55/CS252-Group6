# docs_log_beamer: number fixes in task/Week9/Report_Beamer/beamer.tex

Source: _REPORT_CORRECTIONS.md (RC), _REPORT_TABLES.md (D1-D5), T1/T1b/T2/T4b/T5 evidence, mirroring _EDIT_LOG_main_tex.md. All numbers are simulation (seed 42), not field data. Not committed. Brace balance: both balanced (orig 3050, new 3047 after shortening text); begin/end 222/222.

| # | file:line (orig) | old | new | evidence |
|--|--|--|--|--|
| 1 | beamer.tex:388 | `Achieved $\mathbf{p_{50}=12.76\text{ ms}}$, $\mathbf{p_{95}=28.45\text{ ms}}$ (vs. $19.69\text{ ms}$ Dijkstra baseline).` | `$p_{50}$ met by all methods; $p_{95}<50$ ms only on compiled-snapshot path I4 ($\mathbf{p_{50}=22.2\text{ ms}}$, $\mathbf{p_{95}=46.9\text{ ms}}$); real TD-$A^*$ $p_{95}=53.7$ ms (early-stop Dijkstra: $32.3$ / $78.1$ ms). Simulation, seed 42.` | RC1-3 |
| 2 | beamer.tex:389 | `(down from $67\%$ V1, $56\%$ V2).` | `(down from $64\%$ V1, $52\%$ V2; simulation, seed 42).` | RC6 |
| 3 | beamer.tex:390 | `Achieved $\mathbf{11.59\%}$ on peak scenario S2 (down from $52.88\%$ V1, $46\%\text{--}53\%$ V2).` | `Achieved $\mathbf{11.75\%}$ on peak scenario S2 (down from $53.3\%$ V1, $45.9\%$ V2; simulated travel time, seed 42, not field data).` | RC7-8 |
| 4 | beamer.tex:391 | `Unlock the $\mathbf{\sim 9\%}$ \texttt{NO\_SAFE\_ROUTE} trips in wide-flood S3 via $V_{\text{hub}}$ (QD 18) \& departure shift (QD 17).` | `S3: $24\%$ \texttt{NO\_SAFE\_ROUTE} (S2: $15\%$); $V_{\text{hub}}$ (QD 18) lifts completion $76\%\to78\%$ (S3), $85\%\to91\%$ (S2); departure shift (QD 17). Simulation.` | RC9 |
| 5 | beamer.tex:852 | `$O(1)$ hash lookup cuts $p_{50}$ by $\mathbf{3.25\text{ ms}}$ and drops S2 MAPE from $\mathbf{52.9\% \to 11.6\%}$.` | `Snapshot compilation cuts $p_{50}$ from $\mathbf{25.0\to22.2\text{ ms}}$ (QD 2) and S2 MAPE drops from $\mathbf{53.3\% \to 11.75\%}$ (simulation, seed 42).` | RC5,7 |
| 6 | beamer.tex:1059 | `3.00 ms & 6.87 ms & N/A` | `5.0 ms & 10.3 ms & N/A` | T1 |
| 7 | beamer.tex:1060 | `19.69 ms & 37.58 ms & 5,011` | `32.3 ms & 78.1 ms & 5,084` | T1 |
| 8 | beamer.tex:1061 | `16.01 ms & 40.68 ms & 3,760` | `25.0 ms & 53.7 ms & 3,830` | T1 |
| 9 | beamer.tex:1062 | `TD-$A^*$ + Memoization} & \textbf{12.76 ms} & \textbf{28.45 ms} & \textbf{3,760}` | `TD-$A^*$ + Compiled Snapshot} & \textbf{22.2 ms} & \textbf{46.9 ms} & \textbf{3,830}` | T1 |
| 10 | beamer.tex:1066 | `\textcolor{textMuted}{*I1 ignores dynamic flood depth \& discrete intersection signal delays.}}` | `\textcolor{textMuted}{*I1 ignores dynamic flood depth \& signal delays. Simulation (seed 42), 50 OD pairs; $p_{95}<50$ ms only on benchmark path I4 (I1 is a static baseline).}}` | D1,D2 |
| 11 | beamer.tex:1088 | `\textbf{25\% Search Pruning (I2 $\to$ I3):} Haversine lower bound cuts expansions from $5{,}011 \to 3{,}760$ nodes` | `\textbf{24.7\% Search Pruning (I2 $\to$ I3):} Haversine lower bound cuts expansions from $5{,}084 \to 3{,}830$ nodes` | RC4 |
| 12 | beamer.tex:1089 | `\textbf{$O(1)$ Memoization (I3 $\to$ I4, QD 2):} Pre-computing $D_{\text{base}}[v]$ removes repeated node-attribute parsing inside $A^*$, dropping $p_{50}$ by \textbf{3.25\,ms} to \textbf{12.76\,ms} ($p_{95} = 28.45\text{ ms} < 50\text{ ms}$ SLA).` | `\textbf{Snapshot Compilation (I3 $\to$ I4, QD 2):} Pre-compiling all edge costs (\texttt{compile\_snapshot}) drops $p_{50}$ \textbf{25.0 $\to$ 22.2\,ms} ($p_{95}$ 53.7 $\to$ 46.9\,ms); the $D_{\text{base}}[v]$ table alone gives no measurable gain.` | RC5,2.1 |
| 13 | beamer.tex:1115 | `bar width=14pt, ymin=0, ymax=55,` | `bar width=14pt, ymin=0, ymax=95,` | chart |
| 14 | beamer.tex:1117 | `I4 (Memoized $A^*$)}` | `I4 (Compiled $A^*$)}` | label |
| 15 | beamer.tex:1124 | `coordinates {(I1,3.00) (I2,19.69) (I3,16.01) (I4,12.76)}` | `coordinates {(I1,5.0) (I2,32.3) (I3,25.0) (I4,22.2)}` | T1 |
| 16 | beamer.tex:1125 | `coordinates {(I1,6.87) (I2,37.58) (I3,40.68) (I4,28.45)}` | `coordinates {(I1,10.3) (I2,78.1) (I3,53.7) (I4,46.9)}` | T1 |
| 17 | beamer.tex:1131 | `Compiled Time-Dependent $A^*$ (I4) achieves $p_{50} = 12.76\text{ ms}$ and $p_{95} = 28.45\text{ ms}$ --- well below the $50\text{ ms}$ real-time SLA (red dashed line).` | `Simulation (seed 42). $p_{95}<50$ ms only on benchmark path I4 (compiled snapshot, $46.9$ ms); real \texttt{plan\_route} TD-$A^*$ $p_{95}=53.7$ ms; if the overlay changes every query, $p_{95}>50$ ms for every method (red dashed line = 50 ms).` | D2,RC3 |
| 18 | beamer.tex:1426 | `cuts $25\%$ nodes ($5{,}011 \to 3{,}760$)` | `cuts $24.7\%$ nodes ($5{,}084 \to 3{,}830$)` | RC4 |
| 19 | beamer.tex:1428 | `Memoized Signal Hash $D_{\text{base}}[v]$ & On-the-fly node lookup & $O(1)$ lookup cuts $p_{50}$ from $16.01 \to 12.76\text{ ms}$ (Temporal Decomp.)` | `Memoized Signal Hash $D_{\text{base}}[v]$ & On-the-fly node lookup & Table alone: no measurable gain; snapshot compilation $p_{50}$ $25.0 \to 22.2\text{ ms}$ (Temporal Decomp.)` | RC5 |
| 20 | beamer.tex:1430 | `vs. $56\%$ V2 &` | `vs. $52\%$ V2 &` | RC6 |
| 21 | beamer.tex:1452 | `drops S2 MAPE from $52.9\%$ to $11.59\%$` | `drops S2 MAPE from $53.3\%$ to $11.75\%$ (sim.)` | RC7 |
| 22 | beamer.tex:1508 | `2-leg hub transfer unlocks $\sim 9\%$ isolated trips;` | `2-leg hub transfer rescues 2/24 (S3), 6/15 (S2) isolated trips;` | RC9 |
| 23 | beamer.tex:1353 | `In wide-flood scenario S3, $\sim 9\%$ of scooter trips are completely isolated` | `In wide-flood scenario S3, $24\%$ of simulated trips are completely isolated (S2: $15\%$)` | RC9 |
| 24 | beamer.tex:1529 | `& 33.0\% & 67\% & 52.88\% &` | `& 30.0\% & 64\% & 53.3\% &` | T2 |
| 25 | beamer.tex:1530 | `& 44.0\% & 56\% & 46\%--53\% &` | `& 42.0\% & 52\% & 45.9\% &` | T2 |
| 26 | beamer.tex:1531 | `\textbf{91.0\%*} & \textbf{0\% (model $\mathcal{I}_1$)} & \textbf{11.59\%}` | `\textbf{85.0\%*} & \textbf{0\% (model $\mathcal{I}_1$)} & \textbf{11.75\%}` | T2 |
| 27 | beamer.tex:1535 | `*Remaining $\sim 9\%$ trips in severe wide-flood scenario S3 safely halt (\texttt{NO\_SAFE\_ROUTE}) in V3, then unlocked via v2.0 $V_{\text{hub}}$ transfer (QD 18).` | `*Remaining $15\%$ ($15/100$) trips in S2 safely halt (\texttt{NO\_SAFE\_ROUTE}; V1/V2: $6\%$); $V_{\text{hub}}$ (QD 18) rescues 6 ($85\%\to91\%$). Simulation (seed 42), not field data.` | T2,T5 |
| 28 | beamer.tex:1545 | `sending $56\%$ of simulated trips` | `sending $52\%$ of simulated trips` | RC6 |
| 29 | beamer.tex:1546 | `yields $46\%\text{--}53\%$ MAPE in peak-hour scenario S2.` | `yields $45.9\%\text{--}53.3\%$ MAPE in peak-hour scenario S2.` | RC7 |
| 30 | beamer.tex:1556 | `cuts S2 MAPE from $52.88\%$ down to $11.59\%$.` | `cuts S2 MAPE from $53.3\%$ down to $11.75\%$ (simulation, seed 42).` | RC7-8 |
| 31 | beamer.tex:1584 | `coordinates {(V1,33) (V2,44) (V3,91)}` | `coordinates {(V1,30) (V2,42) (V3,85)}` | T2 |
| 32 | beamer.tex:1585 | `coordinates {(V1,67) (V2,56) (V3,0)}` | `coordinates {(V1,64) (V2,52) (V3,0)}` | T2 |
| 33 | beamer.tex:1586 | `coordinates {(V1,52.88) (V2,49.50) (V3,11.59)}` | `coordinates {(V1,53.3) (V2,45.9) (V3,11.75)}` | T2 |
| 34 | beamer.tex:1591 | `Note: V2 MAPE plotted at midpoint $49.5\%$ of observed $46\%\text{--}53\%$ range; remaining $9\%$ in V3 are safely halted (\texttt{NO\_SAFE\_ROUTE}).` | `Note: S2, T-base truth, simulation (seed 42); V2 MAPE $45.9\%$; remaining $15\%$ in V3 are safely halted (\texttt{NO\_SAFE\_ROUTE}).` | T2 |
| 35 | beamer.tex:1607 | `Team-collected ETA logs with screenshots across Morning / Noon / Evening on Dien Bien Phu, Xo Viet Nghe Tinh, Nguyen Gia Tri (D2), Dinh Bo Linh, QL13, Thanh Da, and Phan Dang Luu.` | `\textit{Not yet collected (planned 7 corridors $\times$ Morning / Noon / Evening; repo has only 2 rows, no screenshots) --- no Google Maps MAPE is claimed.}` | D5 |
| 36 | beamer.tex:471 | `Runs scenarios S2/S3 and Google Maps ground truth;` | `Runs scenarios S2/S3 (Google Maps ground truth: not yet collected);` | D5 |
| 37 | beamer.tex:1612 | `Avg. ETA reduction, floods avoided, and total 9-slot scan latency ($9 \times 12.8\text{ ms} \approx 115\text{ ms}$).` | `64 demo queries: earliest arrival = leave now in 64/64; $-4.93$ min mean in-vehicle time if min-ETA slot chosen; 9-slot scan p50 $\approx 0.25$ s, p95 $\approx 1.9$ s (simulation).` | T4b |
| 38 | beamer.tex:1613 | `Recovery of $\sim 9\%$ isolated S3 trips ($91\% \to$ target $\sim 100\%$ safe completion).` | `Completion S3 $76\%\to78\%$ (2/24 rescued), S2 $85\%\to91\%$ (6/15) (simulation, seed 42).` | T5 |
| 39 | beamer.tex:1615 | `Quantifying lookup savings behind the $3.25\text{ ms}$ $p_{50}$ drop.` | `$D_{\text{base}}$ table alone: no measurable gain (T1b); drop $25.0\to22.2$ ms from \texttt{compile\_snapshot}.` | RC5 |
| 40 | beamer.tex:212 | `\textbf{(c) Departure-Time Advice (v2.0):} Wait until` | `\textbf{(c) Departure-Time Advice (v2.0; illustrative numbers, not measured):} Wait until` | RC12 |
| 41 | beamer.tex:1344 | `\textbf{Real Impact:} Departing at 17:30` | `\textbf{Illustrative example (not a measured result):} Departing at 17:30` | RC12 |
| 42 | beamer.tex:~206 | `SAMPLE OUTPUT RETURNED TO COMMUTER` | `SAMPLE OUTPUT (ILLUSTRATIVE, NOT MEASURED)` | RC12 |

## Left unfixed

- 0.2 s Regex fallback (lines ~392, 419, 729, 824, 1321, 1504, 1614) and 'Overlay < 1 ms' (392, 1262, 1482): RC#10 numbers come from benchmarks/routing/report_micro.py with no output file in evidence; kept as design targets, not verified.
- Google Maps: no 56 pairs / 23.07% was ever on the slides; none added (D5, source file missing). Corridor claim at ~1607 now says not yet collected. Team-role lines (~1652, ~1695 'GMaps data lead', 'Google Maps MAPE script') left unchanged; owner should confirm.
- 'O(1) memoization' design wording (~643, 781, 891, 1691) left: code does implement the D_base table; only the performance claim was corrected.
- Examples (a)-(b) 26/23 min and demo script lines (~1718, ~1742: 17:00 flooded vs 17:30 dry) not changed numerically; (a)-(c) labelled illustrative via frame column head, ~1344 relabelled. Demo-script lines still imply the 17:30 advice.
- No hub 76/85% claims existed elsewhere; other grep hits for 9% were all fixed above.
- Not compiled (no LaTeX toolchain). Caption/footnote text lengthened at ~388, ~1066, ~1131, ~1535: check overfull frames.862: V1/V2 MAPE 46-53 -> 45.9-53.3 (V2 45.9, V1 53.3; T2 evidence)

## Update 09:55: Google Maps data received
- L471, L390, L1607: "not yet collected" / "Achieved 11.75 %" replaced by the 60-trip comparison (MAPE 23.07 %, 4 no-route) and "Not met" against the <= 8 % target. Evidence: tests/evaluation_results/w10/T3_gmaps_eta.md.

## Update 10:30: re-run on submitted code
- L471, L390, Google Maps bullet: headline 21.60 % (submitted code, 60/60 routed), 23.07 % kept as the 30/11 build value. Evidence: T3b_gmaps_eta_current_code.md.
