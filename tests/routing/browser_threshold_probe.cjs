// F-0001: run the shipped browser router on a one-edge graph flooded exactly at H_safe.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
global.calculateDistanceM = (lat1, lon1, lat2, lon2) => {
  const r = Math.PI / 180, a = Math.sin((lat2 - lat1) * r / 2) ** 2
    + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin((lon2 - lon1) * r / 2) ** 2;
  return 2 * 6371000 * Math.asin(Math.sqrt(a));
};
global.BINH_THANH_GRAPH = {
  nodes: [[10.8, 106.71], [10.8, 106.711]],
  // [u, v, drive_s, length_m, access bits (moto | car << 2), signal_s, mids, preset_flood]
  edges: [[0, 1, 10, 110, 1 | (1 << 2), 0, [], 1]],
  v_max_mps: 20, snap_limit_m: 300, basin_edges: {}, underpasses: {}, terrain_m: {},
  traffic: {peak_hours: [7.5, 17.5], min_speed_factor: 0.6, sigma_hours: 1},
  flood: {threshold_m: 0.1, universal_limit_m: 0.5, tier_multiplier: 1},
  alternatives: {attempts: 0, penalty: 2, max_overlap: 0.5, max_eta_ratio: 1.5},
};
vm.runInThisContext(fs.readFileSync(path.join(__dirname, '../../src/smartroute/routing/browser.js'), 'utf8'));
const rows = [];
for (const [veh, h] of Object.entries({SCOOTER_AUTO:20, SEDAN:25, MOTORBIKE_MANUAL:30, SUV:50})) {
  for (const depth of [h - 1, h, h + 1]) {
    const r = browserRoutes({lat:10.8, lon:106.71}, {lat:10.8, lon:106.711}, veh, h, 3, depth, []);
    rows.push({veh, h, depth, found: Boolean(r && r.edgeIds.length)});
  }
}
process.stdout.write(JSON.stringify(rows));
