# Dy demo merge state

| Step | Status | Commit | Check result |
| --- | --- | --- | --- |
| 1. Sync | DONE | 31fa20db57690b8fa54b64f0100085f5692bfe0a | Fast-forward check passed. origin/demo = ffaeefe, merge base = 91cc956, four incoming commits. |
| 2. Pre-flight | DONE | 31fa20db57690b8fa54b64f0100085f5692bfe0a | 1052 passed, 6 skipped, 1 deselected, 44 subtests passed. Pydantic 2.14.4. |
| 3. Merge | DONE | 7f743e0d93629635081cfc3242b6d3c81320c679 | Conflict-free two-parent merge. Exactly 16 expected paths, +963/−6. |
| 4. Consensus fallback | DONE | cd49c61d3b / 216b100a65 | Blocked import reproduced NameError before D1. RSS source and reporter identity also verified end to end. 19 focused tests passed. |
| 5. W9 fixes and evidence | DONE | a595f2899b5b388cee30a5e20bf43e345d37c79f | Both scenario scripts, chart and offline MAPE reran on 7cd37a7. 11 W9 tests passed. All eight hashes reproduced. |
| 6. Protected invariants | DONE | a595f2899b5b388cee30a5e20bf43e345d37c79f | P1–P8 PASS. P6 matches 873e7f4 exactly after the published upstream UI update. |
| 7. Full suite | DONE | a595f2899b5b388cee30a5e20bf43e345d37c79f | 1072 passed, 6 skipped, 1 deselected, 44 subtests passed. Zero failures. All six RSS tests ran with Pydantic. |
| 8. Push | DONE | 477959c3cffef960b637b8974f19546bec0fa56a | Normal push accepted from 873e7f4 to 477959c. A subsequent fetch confirmed this exact published SHA. |

Next action — None. The verified merge and W9 evidence are published.

PRE = `31fa20db57690b8fa54b64f0100085f5692bfe0a`.

Active checkout: `/Users/bao/Documents/ChatGPT/CS252/tmp/dy-demo-merge-wzudstuz/CS252-Group6`. The original demo_fix passed its ff-only check but already contained unpublished commit 09d3a2a and local edits. The isolated demo_fix starts at the fetched remote tip.

Updated upstream integration base = `873e7f4b4810baac52fdca77c14d8daaae9a70bd`. Original Step 1 PRE remains recorded above.
