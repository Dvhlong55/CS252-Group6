// Execute the exact script shipped in the generated HTML, without a map or network.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '../../smartroute_demo.html'), 'utf8');
global.window = {};
// The shipped script also wires UI handlers at load; give it an inert DOM.
const inert = new Proxy(function () {}, {get: (t, k) => (k === Symbol.toPrimitive ? () => '' : inert), apply: () => inert});
global.document = inert;
global.localStorage = {getItem: () => null, setItem() {}, removeItem() {}};
vm.runInThisContext(html.split('<script>').pop().split('</script>')[0]);

const points = Object.fromEntries(Object.entries(LANDMARKS).map(([id,p]) => [id, [p.lat, p.lon]]));
const rows = [];
let seed = 2522026;
function nextNode() {
  seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
  return seed % BINH_THANH_GRAPH.nodes.length;
}
for (const [veh, h] of Object.entries({SCOOTER_AUTO:20, SEDAN:25, MOTORBIKE_MANUAL:30, SUV:50})) {
  for (const hour of [10, 17.5]) {
    const hydro = computeClientHydrology('2026-11-21', hour === 10 ? '10:00' : '17:30');
    const zones = hydro.zones.slice(1).filter(z => z.depthCm > 0).map(z => ({...z, basinId:z.id}));
    const state = clientSnapshot(veh, h, hour, hydro.primaryDepthCm, zones);
    const starts = new Map(), ends = new Map();
    function snap(id, point, dest) {
      const cache = dest ? ends : starts;
      if (!cache.has(id)) cache.set(id, snapToGraphNode(...point, veh, dest));
      return cache.get(id);
    }
    function query(a, b, sample = false) {
      const coordinates = sample ? BINH_THANH_GRAPH.nodes : points;
      const s = snap(a, coordinates[a], false);
      const t = a === b ? s : snap(b, coordinates[b], true);
      const r = runClientAStar(s, t, state);
      rows.push({a, b, veh, hour, s, t, sample, ids:r?.edgeIds, sec:r?.total_time_s, dist:r?.distance_m});
    }
    for (const a of Object.keys(points)) for (const b of Object.keys(points)) query(a, b);
    for (let i = 0; i < 128; i++) query(nextNode(), nextNode(), true);
  }
}
process.stdout.write(JSON.stringify({points, rows}));
