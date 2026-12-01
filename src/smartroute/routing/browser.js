// Standalone implementation of the V3 departure snapshot in costs.py.
let browserGraph;
function ensureGraphBuilt() {
  if (browserGraph) return browserGraph;
  const {nodes, edges} = BINH_THANH_GRAPH;
  const outgoing = nodes.map(() => []);
  const allowedIn = new Uint8Array(nodes.length);
  const allowedOut = new Uint8Array(nodes.length);
  edges.forEach(([u, v, , , access], id) => {
    outgoing[u].push(id);
    const modes = (access & 3 ? 1 : 0) | (access >> 2 ? 2 : 0);
    allowedOut[u] |= modes;
    allowedIn[v] |= modes;
  });
  return browserGraph = {outgoing, allowedIn, allowedOut};
}

function snapToGraphNode(lat, lon, tier, destination = false) {
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) return -1;
  const graph = ensureGraphBuilt();
  const allowed = destination ? graph.allowedIn : graph.allowedOut;
  const mask = tier === 'SEDAN' || tier === 'SUV' ? 2 : 1;
  let best = -1, distance = Infinity;
  BINH_THANH_GRAPH.nodes.forEach(([y,x], i) => {
    if (!(allowed[i] & mask)) return;
    const d = calculateDistanceM(lat, lon, y, x);
    if (d < distance) { best = i; distance = d; }
  });
  return distance <= BINH_THANH_GRAPH.snap_limit_m ? best : -1;
}

function segmentTouchesDisk(a, b, zone) {
  const metres = 6371000 * Math.PI / 180;
  const east = metres * Math.cos((a[0] + b[0] + zone.lat) * Math.PI / 540);
  const ax = (a[1] - zone.lon) * east, ay = (a[0] - zone.lat) * metres;
  const dx = (b[1] - a[1]) * east, dy = (b[0] - a[0]) * metres;
  const length2 = dx * dx + dy * dy;
  const t = length2 ? Math.min(1, Math.max(0, -(ax * dx + ay * dy) / length2)) : 0;
  return Math.hypot(ax + t * dx, ay + t * dy) <= zone.radiusM;
}

function edgeTouchesDisk(edge, zone) {
  const nodes = BINH_THANH_GRAPH.nodes;
  let last = nodes[edge[0]];
  for (const p of edge[6] || []) {
    if (segmentTouchesDisk(last, p, zone)) return true;
    last = p;
  }
  return segmentTouchesDisk(last, nodes[edge[1]], zone);
}

function clientSnapshot(tier, hSafeCm, hour, presetDepthCm, reports) {
  const {edges, traffic, flood} = BINH_THANH_GRAPH;
  const peakDistance = Math.min(...traffic.peak_hours.map(peak => Math.abs((hour - peak + 36) % 24 - 12)));
  const speedFactor = 1 - (1 - traffic.min_speed_factor) * Math.exp(-0.5 * (peakDistance / traffic.sigma_hours) ** 2);
  // QĐ8: T_signal = D_base[v] / C_queue(t); C_queue has its own profile in [0.4, 1].
  const queue = BINH_THANH_GRAPH.queue || {peak_hours: traffic.peak_hours, sigma_hours: traffic.sigma_hours, min_factor: traffic.min_speed_factor};
  const queueDistance = Math.min(...queue.peak_hours.map(peak => Math.abs((hour - peak + 36) % 24 - 12)));
  const queueFactor = 1 - (1 - queue.min_factor) * Math.exp(-0.5 * (queueDistance / queue.sigma_hours) ** 2);
  const limit = Math.min(hSafeCm, flood.universal_limit_m * 100);
  const threshold = flood.threshold_m * 100;
  const car = tier === 'SEDAN' || tier === 'SUV';
  const times = new Float64Array(edges.length), depths = new Float64Array(edges.length);
  const access = new Uint8Array(edges.length);
  const community = [];
  for (const r of reports) {
    const affected = BINH_THANH_GRAPH.basin_edges[r.basinId];
    if (affected) {
      for (const id of affected) depths[id] = Math.max(depths[id], r.depthCm);
    } else {
      community.push(r);
    }
  }
  edges.forEach((e, id) => {
    access[id] = car ? e[4] >> 2 : e[4] & 3;
    let depth = Math.max(depths[id], e[7] ? presetDepthCm : 0);
    for (const report of community) {
      if (report.depthCm > depth && edgeTouchesDisk(e, report)) depth = report.depthCm;
    }
    depths[id] = depth;
    if (!access[id] || depth >= limit) {
      times[id] = Infinity;
      return;
    }
    const drag = depth <= threshold ? 1 : 1 + flood.tier_multiplier * (depth - threshold) / (hSafeCm - threshold);
    const drive = e[8]?.[tier] ?? e[2];
    times[id] = drive / speedFactor * drag + e[5] / queueFactor;
  });
  return {times, depths, limit, access, tier, speedFactor, queueFactor};
}

function runClientAStar(start, goal, snapshot, penalties) {
  if (start < 0 || goal < 0) return null;
  const {nodes, edges, v_max_mps} = BINH_THANH_GRAPH;
  const {outgoing} = ensureGraphBuilt();
  // Each node has labels for the initial access roads, public roads and final access roads.
  const size = nodes.length;
  const scores = new Float64Array(size * 3).fill(Infinity);
  const parents = new Int32Array(scores.length).fill(-1);
  const parentEdge = new Int32Array(scores.length);
  const closed = new Uint8Array(scores.length);
  const heap = [];
  function push(item) {
    let i = heap.length;
    heap.push(item);
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (heap[p][0] <= item[0]) break;
      heap[i] = heap[p];
      i = p;
    }
    heap[i] = item;
  }
  function pop() {
    const top = heap[0], last = heap.pop();
    if (heap.length) {
      let i = 0;
      while (2 * i + 1 < heap.length) {
        let child = 2 * i + 1;
        if (child + 1 < heap.length && heap[child + 1][0] < heap[child][0]) child++;
        if (heap[child][0] >= last[0]) break;
        heap[i] = heap[child];
        i = child;
      }
      heap[i] = last;
    }
    return top[1];
  }
  scores[start] = 0;
  push([0, start]);
  let finish = -1;
  while (heap.length) {
    const label = pop(), u = label % size;
    if (u === goal) { finish = label; break; }
    if (closed[label]) continue;
    closed[label] = 1;
    const phase = Math.floor(label / size);
    for (const id of outgoing[u]) {
      const v = edges[id][1];
      const restricted = snapshot.access[id] === 2;
      if (phase === 2 && !restricted) continue;
      const nextPhase = restricted ? (phase === 0 ? 0 : 2) : 1;
      const next = nextPhase * size + v;
      if (closed[next]) continue;
      const cost = scores[label] + snapshot.times[id] * (penalties?.get(id) ?? 1);
      if (cost < scores[next]) {
        scores[next] = cost;
        parents[next] = label;
        parentEdge[next] = id;
        push([cost + calculateDistanceM(...nodes[v], ...nodes[goal]) / v_max_mps, next]);
      }
    }
  }
  if (finish < 0) return null;
  const edgeIds = [];
  for (let label = finish; label !== start; label = parents[label]) edgeIds.push(parentEdge[label]);
  edgeIds.reverse();
  const coords = [nodes[start]];
  let total = 0, length = 0, maxDepth = 0, delay = 0, rolling = 0, signals = 0;
  const underpasses = [];
  const terrain = [];
  let lastUnderpass;
  for (const id of edgeIds) {
    const e = edges[id];
    for (const p of e[6] || []) coords.push(p);
    coords.push(nodes[e[1]]);
    total += snapshot.times[id];
    length += e[3];
    rolling += (e[8]?.[snapshot.tier] ?? e[2]) / snapshot.speedFactor;
    delay += e[5] / snapshot.queueFactor;
    signals += Number(e[5] > 0);
    const label = BINH_THANH_GRAPH.underpasses[id];
    if (label && label !== lastUnderpass) underpasses.push(label);
    lastUnderpass = label;
    const elevation = BINH_THANH_GRAPH.terrain_m[id];
    if (elevation != null) terrain.push(elevation);
    maxDepth = Math.max(maxDepth, snapshot.depths[id]);
  }
  return {coords, edgeIds, distance_m:length, total_time_s:total,
          eta_minutes:edgeIds.length ? Math.max(1, Math.round(total / 60)) : 0, max_depth_m:maxDepth / 100,
          details:{edge_count:edgeIds.length, signal_count:signals, signal_s:delay,
            terrain_edges:terrain.length, terrain_min_m:terrain.length ? Math.min(...terrain) : null,
            terrain_max_m:terrain.length ? Math.max(...terrain) : null,
            water_delay_s:Math.max(0, total - rolling - delay), max_depth_cm:maxDepth, underpasses}};
}

function browserRoutes(origin, destination, tier, hSafeCm, hour, presetDepthCm, reports) {
  const s = snapToGraphNode(origin.lat, origin.lon, tier);
  const t = origin.lat === destination.lat && origin.lon === destination.lon
    ? s : snapToGraphNode(destination.lat, destination.lon, tier, true);
  const state = clientSnapshot(tier, hSafeCm, hour, presetDepthCm, reports);
  const best = runClientAStar(s, t, state);
  if (!best || !best.edgeIds.length) return best;
  if (presetDepthCm >= state.limit || reports.some(r => r.depthCm >= state.limit)) {
    const dry = runClientAStar(s, t, clientSnapshot(tier, hSafeCm, hour, 0, []));
    const depth = dry.edgeIds.reduce((d, id) => Math.max(d, state.depths[id]), 0);
    if (depth >= state.limit) {
      best.comparison = {...dry, blocked:true, depth_cm:depth};
      return best;
    }
  }
  const config = BINH_THANH_GRAPH.alternatives;
  const bestEdges = new Set(best.edgeIds), penalties = new Map();
  let previous = best;
  for (let i = 0; i < config.attempts; i++) {
    for (const e of previous.edgeIds) penalties.set(e, (penalties.get(e) || 1) * config.penalty);
    const candidate = runClientAStar(s, t, state, penalties);
    if (!candidate) break;
    const shared = candidate.edgeIds.reduce((m, id) => m + (bestEdges.has(id) ? BINH_THANH_GRAPH.edges[id][3] : 0), 0);
    if (shared < config.max_overlap * Math.min(candidate.distance_m, best.distance_m)
        && candidate.total_time_s <= best.total_time_s * config.max_eta_ratio) {
      best.comparison = candidate;
      break;
    }
    previous = candidate;
  }
  return best;
}

function findBrowserEscapeJunction(edgeIds, fromEdgeIdx, tier, hSafeCm, threatLat, threatLon, surgeDepthCm, dhDtCmPerMin = 6.0, speedMps = 8.33) {
  if (!Array.isArray(edgeIds) || !edgeIds.length) return null;
  const {nodes, edges} = BINH_THANH_GRAPH;
  const {outgoing} = ensureGraphBuilt();
  const car = tier === 'SEDAN' || tier === 'SUV';
  const startIdx = Math.max(0, Math.min(edgeIds.length - 1, fromEdgeIdx | 0));

  // Locate downstream threatened edge closest to hazard or exceeding clearance within lookahead
  let threatIdx = -1;
  let distAcc = 0;
  let threatDistM = 0;
  let entryTimeS = 0;
  let crossTimeS = 0;
  for (let i = startIdx; i < edgeIds.length; i++) {
    const e = edges[edgeIds[i]];
    const lenM = e[3] || 35;
    const crossS = lenM / Math.max(speedMps, 1);
    const n1 = nodes[e[0]], n2 = nodes[e[1]];
    const midLat = (n1[0] + n2[0]) / 2, midLon = (n1[1] + n2[1]) / 2;
    const dHazard = calculateDistanceM(midLat, midLon, threatLat, threatLon);
    const rateCmPerS = dhDtCmPerMin / 60.0;
    const projExitCm = surgeDepthCm + rateCmPerS * (entryTimeS + crossS);
    if ((surgeDepthCm > 0 || dhDtCmPerMin > 0) && (dHazard <= 120 || projExitCm >= hSafeCm)) {
      threatIdx = i;
      threatDistM = distAcc;
      crossTimeS = crossS;
      break;
    }
    distAcc += lenM;
    entryTimeS += crossS;
  }
  if (threatIdx < 0) {
    if (surgeDepthCm <= 0 && dhDtCmPerMin <= 0) {
      return {
        triggered: false,
        point_of_no_return: false,
        threat_status: 'SAFE',
        dh_dt_cm_per_min: 0,
        safety_buffer_s: null,
        distance_to_threat_m: null,
        decision_node_id: null,
        decision_coord: null,
        distance_to_decision_node_m: null,
        decision_window_s: null,
        escape_edge_id: null,
        escape_coords: []
      };
    }
    threatIdx = Math.min(edgeIds.length - 1, startIdx + 2);
    crossTimeS = (edges[edgeIds[threatIdx]][3] || 35) / Math.max(speedMps, 1);
  }

  const rateCmPerS = Math.max(0.01, dhDtCmPerMin / 60.0);
  const ttuS = Math.max(0, (hSafeCm - Math.min(hSafeCm, surgeDepthCm)) / rateCmPerS);
  const safetyBufferS = ttuS - crossTimeS;

  // Walk backwards from threatIdx to startIdx looking for last upstream safe turnoff node
  let decisionNodeId = edges[edgeIds[threatIdx]][0];
  let escapeEdgeId = null;
  let distToJunctionM = threatDistM;
  let runningDist = threatDistM;

  for (let j = threatIdx; j >= startIdx; j--) {
    const u = edges[edgeIds[j]][0];
    const prevU = j > 0 ? edges[edgeIds[j - 1]][0] : -1;
    let fallbackUTurn = null;
    for (const candId of outgoing[u] || []) {
      if (candId === edgeIds[j]) continue;
      const ce = edges[candId];
      const allowed = car ? (ce[4] >> 2) : (ce[4] & 3);
      if (!allowed) continue;
      // Avoid selecting an escape edge whose midpoint lies inside the flooded surge core
      const cn1 = nodes[ce[0]], cn2 = nodes[ce[1]];
      if (cn1 && cn2 && surgeDepthCm >= hSafeCm) {
        const cMidLat = (cn1[0] + cn2[0]) / 2, cMidLon = (cn1[1] + cn2[1]) / 2;
        if (calculateDistanceM(cMidLat, cMidLon, threatLat, threatLon) <= 60) continue;
      }
      if (prevU >= 0 && ce[1] === prevU) {
        if (fallbackUTurn === null) fallbackUTurn = candId;
        continue;
      }
      decisionNodeId = u;
      escapeEdgeId = candId;
      distToJunctionM = runningDist;
      j = -1;
      break;
    }
    if (escapeEdgeId === null && fallbackUTurn !== null) {
      decisionNodeId = u;
      escapeEdgeId = fallbackUTurn;
      distToJunctionM = runningDist;
      break;
    }
    if (j > startIdx) {
      runningDist = Math.max(0, runningDist - (edges[edgeIds[j - 1]][3] || 35));
    }
  }

  const decCoord = nodes[decisionNodeId];
  let escapeCoords = [];
  if (escapeEdgeId !== null) {
    const ce = edges[escapeEdgeId];
    escapeCoords = [nodes[ce[0]], ...(ce[6] || []), nodes[ce[1]]];
  }
  return {
    triggered: true,
    point_of_no_return: true,
    threat_status: surgeDepthCm >= hSafeCm ? 'UNSAFE_NOW' : 'CRITICAL',
    dh_dt_cm_per_min: Number(dhDtCmPerMin.toFixed(1)),
    safety_buffer_s: Number(safetyBufferS.toFixed(1)),
    distance_to_threat_m: Math.round(threatDistM),
    decision_node_id: decisionNodeId,
    decision_coord: decCoord,
    distance_to_decision_node_m: Math.round(distToJunctionM),
    decision_window_s: Number((distToJunctionM / Math.max(speedMps, 1)).toFixed(1)),
    escape_edge_id: escapeEdgeId,
    escape_coords: escapeCoords
  };
}
