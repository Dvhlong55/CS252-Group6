"""Micro-benchmarks for the final report KPI 5: overlay update/lookup and regex fallback latency.

Run:  PYTHONPATH=src python benchmarks/routing/report_micro.py
"""
import time, statistics, sys, pickle
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[2] / 'src'))
from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
from smartroute.hazard_parser.query_parser import parse_user_query
ov=InMemoryDeltaOverlay(ttl_s=7200)
# 500 flooded edges, then time one more update (copy-on-write) and one lookup
for i in range(500): ov.add_hazard((i,i+1,0), depth_m=0.2, t_report=0.0)
ts=[]
for i in range(200):
    t=time.perf_counter(); ov.add_hazard((10_000+i,1,0), depth_m=0.2, t_report=0.0); ts.append((time.perf_counter()-t)*1000)
gs=[]
for i in range(2000):
    t=time.perf_counter(); ov.get((i%500,i%500+1,0), 10.0); gs.append((time.perf_counter()-t)*1e6)
size=len(pickle.dumps(ov._tables))
print(f"overlay update p50={statistics.median(ts):.3f} ms p95={sorted(ts)[189]:.3f} ms with ~600 edges; get p50={statistics.median(gs):.2f} us; snapshot pickle {size/1024:.0f} KiB")
qs=["Tầm 17h00 chạy xe Vision từ Ngã tư Hàng Xanh qua Cầu Sài Gòn, ưu tiên an toàn cho xe.","Đi xe Wave từ Chợ Bà Chiểu qua Cầu Sài Gòn, đi gấp","Hàng Xanh -> Landmark 81 bằng SUV lúc 18:15","Lái ô tô Vios từ Đinh Bộ Lĩnh đến Ung Văn Khiêm"]*25
ls=[]
for q in qs:
    t=time.perf_counter(); parse_user_query(q); ls.append((time.perf_counter()-t)*1000)
print(f"regex fallback parse p50={statistics.median(ls):.2f} ms p95={sorted(ls)[94]:.2f} ms max={max(ls):.2f} ms (n={len(ls)})")
