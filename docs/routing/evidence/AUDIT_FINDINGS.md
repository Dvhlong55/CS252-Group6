# T11 adversarial review findings

Fresh source read by the same agent; not an independent human sign-off. A new
Python 3.11 virtualenv was installed from requirements.txt and the editable
package; resolved versions are in audit_dependencies.txt.

| Finding reproduced before change | Correction | Regression evidence |
|---|---|---|
| NaN arrival comparisons could pass | Explicit finite timestamp validation | test_adversarial.py::test_nonfinite_arrival_rejected |
| Empty geometry raised IndexError | Reject short/nonfinite geometry before endpoint access | test_empty_geometry_fails_closed |
| Signal bridge returned negative, NaN or infinite seconds | Reject invalid signal output before cost composition | test_signal_adapter_invalid_output (three parameters) |
| Negative water depth was treated as an expired shallow report | Preserve malformed state; cost/verifier fail closed | test_negative_depth_is_not_silently_evicted |
| Installed bridge with missing export claimed a teammate label | Validate required exports before binding | test_malformed_installed_bridge |
| Cache validation omitted vehicle-specific speeds | Validate every profile speed against finite v_max | test_cache_vehicle_speed_validation |
| Simplified OSM mixed motorcar/width lists allowed restricted links | Conservative aggregation; parse metre width suffix | test_simplified_mixed_access_tags |

Nine adversarial cases failed before correction; eleven cases now pass (including
future hazard and missing-cache checks that already passed). The full suite has
88 passing tests after adding explicit CLOSED/TTL assertions for all four vehicle profiles. Forty-five G-B car-access flags changed; two appear in the
fixture. All sixty golden records passed without regeneration. Three fewer routes
are returned in the seeded safety sweep after respecting those restrictions;
there are still zero unsafe returned edges.

Report tables were refreshed from regenerated CSVs after the graph correction.
The approximate bbox, snapshot deployment, simulated truth and pending human
comprehension review are material limitations, retained explicitly in the report.
