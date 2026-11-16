# Week 8 — trạng thái bàn giao routing

Nguồn yêu cầu: `/Users/bao/.codex/attachments/4988fb2f-3abb-4cce-b9be-a8f3a0d9d5d8/Pasted text.txt`; đã đọc cùng `task_week8.md`, phần THÁI BẢO. Chỉ làm trên `feat/osm-routing-week8`; chỉ commit cục bộ, không push/PR. Không sửa UI hay module đồng đội.

| node | status | evidence (file/commit/command output) | notes |
|---|---|---|---|
| W0 | DONE | `a829945` (fallback/server); commit chứa file này (matrix/script); kiểm tra bootstrap bên dưới | Đúng nhánh; HEAD gốc `73f85a1` bằng `origin/feat/streamlit-demo`; index ban đầu sạch. |
| W1 | TODO | | Sửa fixture rồi chạy routing suite. |
| W2 | TODO | | Smoke HTTP chế độ thường và ép fallback; đọc UI. |
| W3 | TODO | | Script proof offline, JSON/Markdown và kiểm tra live tùy chọn. |
| W4 | TODO | | Ghi chú tích hợp cho Long. |
| W5 | TODO | | Kiến trúc đồ thị cho Trung Duy. |
| W6 | TODO | | Q&A và đối chiếu Dijkstra. |
| W7 | TODO | | Kiểm tra cuối, bàn giao, chờ duyệt push/PR. |

## Môi trường và lệnh tái lập

Chạy từ `/Users/bao/Documents/ChatGPT/CS252/CS252-Group6`:

```sh
PY=/Users/bao/Documents/ChatGPT/CS252/CS252-Group6-demo/.venv/bin/python
export PYTHONPATH=$PWD/src
export MPLCONFIGDIR=${TMPDIR:-/tmp}/mpl
```

Không cài package. Không dùng Python hệ thống. Các thư mục `.lab04_inputs/`, `.week8_inputs/`, `lab04/`, `.DS_Store` giữ ngoài commit. Không tìm thấy `AGENTS.md` ở repo hoặc các thư mục cha qua `rg --files --hidden -g AGENTS.md -g '!.git' -g '!.venv' .` và kiểm tra đường dẫn cha.

## Nhật ký bằng chứng

### W0

- Đã đọc `fallback.py`, diff routing trong `server.py`, `complete_osrm_matrix.py`.
- Lệnh kiểm tra dữ liệu: dùng `$PY` đọc `git show HEAD:data/precomputed_routes.json` và JSON working tree, so sánh mọi key cũ: **200 → 232**, thêm **32**, tất cả entry cũ không đổi. Chạy `git rev-parse HEAD` và `git rev-parse origin/feat/streamlit-demo`: bằng nhau.
- `$PY` in `sys.version`: Python **3.12.16** (chi tiết phiên bản trong đầu ra bootstrap). Không có thay đổi staged trước khi bắt đầu.

## Quy tắc tiếp tục

Sau compaction đọc lại brief ở đường dẫn trên và file này. Tiếp tục node chưa DONE đầu tiên; không làm lại node DONE nếu bằng chứng còn đủ. Mỗi node chuyển DOING trước khi làm, DONE cùng bằng chứng trước commit. Số đo được lấy từ lệnh chạy trong phiên này hoặc proof output, không chép số từ brief.
