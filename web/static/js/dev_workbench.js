/* SmartRoute Dev Simulation Workbench (Strictly /api/dev/* & Isolated Sandbox Partition) */
(function () {
  const { escapeHtml, showToast, createController, bearingDeg } = window.SmartRouteMap;
  const Geo = window.SmartRouteGeocoder;

  let mapCtrl = null;
  let simSessionId = 'dev_' + Math.random().toString(36).slice(2, 8);
  let pickingMode = null; // 'origin' | 'dest' | 'sim_flood'
  let routeList = [];
  let selectedIdx = 0;
  let floodVisible = true;

  // Simulated Drive state (strictly Dev Mode only)
  let simTimer = null;
  let simMarker = null;
  let simStep = 0;

  const endpoints = {
    origin: { key: 'hang_xanh', label: 'Ngã tư Hàng Xanh', lat: 10.8016, lon: 106.7115 },
    dest: { key: 'ftu2', label: 'ĐH Ngoại Thương CS2', lat: 10.8048, lon: 106.7176 },
  };

  function getSimParams() {
    const hSafeCm = Number(document.getElementById('sliderHSafe').value || 20);
    const rainSurge = Number(document.getElementById('sliderRainSurge').value || 0);
    const dateVal = document.getElementById('devDate').value || '2026-11-21';
    const timeVal = document.getElementById('devTime').value || '17:30';
    const useDemo = document.getElementById('chkDemoScenario').checked;
    const includeProd = document.getElementById('chkIncludeProd').checked;
    const tier = hSafeCm >= 45 ? 'SUV' : hSafeCm >= 30 ? 'MOTORBIKE_MANUAL' : hSafeCm >= 25 ? 'SEDAN' : 'SCOOTER_AUTO';
    return { hSafeCm, hSafeM: hSafeCm / 100.0, rainSurge, dateVal, timeVal, useDemo, includeProd, tier };
  }

  function buildEndpointParams(params) {
    if (endpoints.origin.key && endpoints.origin.key !== 'map') {
      params.set('orig', endpoints.origin.key);
    } else {
      params.set('orig', 'map');
      params.set('orig_lat', String(endpoints.origin.lat));
      params.set('orig_lon', String(endpoints.origin.lon));
    }
    if (endpoints.dest.key && endpoints.dest.key !== 'map') {
      params.set('dest', endpoints.dest.key);
    } else {
      params.set('dest', 'map');
      params.set('dest_lat', String(endpoints.dest.lat));
      params.set('dest_lon', String(endpoints.dest.lon));
    }
  }

  function renderAlgoInspector(data) {
    const el = document.getElementById('algoInspectorBox');
    if (!el) return;
    const info = data && data.algorithm_inspector;
    if (!info) {
      el.style.display = 'none';
      return;
    }
    el.style.display = 'block';
    el.innerHTML = `
      <div style="font-weight:800;margin-bottom:5px;color:#9a3412">🔬 Algorithm Inspector (Dynamic A* Safety Gate)</div>
      <div class="metric-grid">
        <div class="metric-cell"><label>Đồ thị Bình Thạnh</label><strong>${info.graph_nodes.toLocaleString()} nút · ${info.graph_edges.toLocaleString()} cạnh</strong></div>
        <div class="metric-cell"><label>Cạnh cắt tỉa (W = +∞)</label><strong style="color:#dc2626">${info.pruned_edges_safety_gate} / ${info.active_wet_edges} cạnh ướt</strong></div>
        <div class="metric-cell"><label>Độ trễ tìm đường</label><strong>${data.latency_ms} ms</strong></div>
        <div class="metric-cell"><label>Đổi tuyến né ngập</label><strong>${info.rerouted_vs_dry_baseline ? 'CÓ (Rerouted)' : 'KHÔNG (Đường gốc an toàn)'}</strong></div>
      </div>
    `;
  }

  function selectRoute(idx) {
    if (!routeList[idx]) return;
    selectedIdx = idx;
    const r = routeList[idx];
    mapCtrl.renderRoutes(routeList, selectedIdx, selectRoute);
    mapCtrl.renderBreakdownCard(document.getElementById('routeBreakdownCard'), r);
    document.getElementById('etaValue').textContent = `${r.eta_minutes} phút`;
    document.getElementById('etaValue').style.color = r.blocked ? '#dc2626' : '#059669';
    document.getElementById('etaSub').textContent = `${(r.distance_m / 1000).toFixed(2)} km · ${r.label}`;
    document.getElementById('btnSimDrive').disabled = Boolean(r.blocked);
  }

  async function runDevRouting() {
    stopSimDrive();
    const s = getSimParams();
    const params = new URLSearchParams({
      veh: s.tier,
      tier: s.tier,
      custom_h: String(s.hSafeM),
      date: s.dateVal,
      time: s.timeVal,
      rain_surge_mm_h: String(s.rainSurge),
      use_demo_scenario: String(s.useDemo),
      include_prod: String(s.includeProd),
      sim_session_id: simSessionId,
      alternatives: 'true',
      inspect_algo: 'true',
    });
    buildEndpointParams(params);

    const fmapParams = new URLSearchParams({
      lat: String(endpoints.origin.lat),
      lon: String(endpoints.origin.lon),
      veh: s.tier,
      custom_h: String(s.hSafeM),
      date: s.dateVal,
      time: s.timeVal,
      rain_surge_mm_h: String(s.rainSurge),
      sim_session_id: simSessionId,
      radius_m: '5000',
    });

    const [routeResp, mapResp] = await Promise.all([
      fetch('/api/dev/route?' + params.toString(), { credentials: 'include' }),
      fetch('/api/dev/flood-map?' + fmapParams.toString(), { credentials: 'include' }),
    ]);

    if (routeResp.status === 403) {
      window.location.href = '/dev-login';
      return;
    }

    const data = await routeResp.json();
    const prov = document.getElementById('devProvenance');
    const wf = data.weather_forecast || {};
    prov.className = 'provenance-card sim';
    prov.innerHTML = `
      <div><strong>🧪 DEV SIMULATION (${escapeHtml(s.dateVal)} ${escapeHtml(s.timeVal)})</strong> · Sandbox: <code>${escapeHtml(simSessionId)}</code></div>
      <div>Triều: <strong>${wf.tide_level_m ?? '—'} m</strong> · Mưa: <strong>${wf.rainfall_1h_mm ?? 0} mm</strong> (+${s.rainSurge} mm/h surge) · C_drain: <strong>${wf.effective_drainage_mm_h ?? '—'} mm/h</strong></div>
    `;

    mapCtrl.renderVerifiedHazards(data.verified_floods || []);

    if (data.status === 'NO_SAFE_ROUTE' || !data.coords || data.coords.length < 2) {
      routeList = [];
      mapCtrl.routeLayer.clearLayers();
      document.getElementById('routeBreakdownCard').style.display = 'none';
      renderAlgoInspector(null);
      document.getElementById('etaValue').textContent = 'NO_SAFE_ROUTE';
      document.getElementById('etaValue').style.color = '#dc2626';
      document.getElementById('etaSub').textContent = data.explanation || 'Mọi tuyến đều vượt ngưỡng chịu ngập H_safe.';
      return;
    }

    routeList = [{ ...data, label: data.is_rerouted ? 'Tuyến né ngập (Dev A*)' : 'Tuyến tối ưu (Dev A*)', blocked: false }];
    if (data.comparison && data.comparison.coords && data.comparison.coords.length >= 2) {
      routeList.push({
        ...data.comparison,
        label: data.comparison.blocked ? `Tuyến khô bị ngập ${data.comparison.depth_cm} cm` : 'Tuyến thay thế',
        blocked: Boolean(data.comparison.blocked),
        latency_ms: data.latency_ms,
      });
    }
    selectRoute(0);
    renderAlgoInspector(data);

    if (mapResp.ok) {
      const fmap = await mapResp.json();
      if (fmap.status === 'OK') mapCtrl.renderFloodMap(fmap);
    }
  }

  function startSimDrive() {
    const r = routeList[selectedIdx];
    if (!r || r.blocked || !r.coords || r.coords.length < 2) return;
    stopSimDrive();
    simStep = 0;
    const btn = document.getElementById('btnSimDrive');
    btn.classList.add('running');
    btn.textContent = '⏹ Dừng mô phỏng';
    document.getElementById('btnInjectRain').style.display = 'inline-flex';

    const icon = L.divIcon({
      className: 'sim-car',
      iconSize: [28, 28],
      iconAnchor: [14, 14],
      html: '<div id="simArrow" style="width:28px;height:28px;border-radius:50%;background:#ea580c;color:#fff;border:2.5px solid #fff;display:flex;align-items:center;justify-content:center;font-weight:800;box-shadow:0 2px 8px rgba(0,0,0,.35)">▲</div>',
    });
    simMarker = L.marker(r.coords[0], { icon, zIndexOffset: 900 }).addTo(mapCtrl.map);

    simTimer = setInterval(() => {
      if (simStep >= r.coords.length) {
        stopSimDrive();
        showToast('✅ Hoàn tất mô phỏng lái xe!');
        return;
      }
      const cur = r.coords[simStep];
      simMarker.setLatLng(cur);
      if (simStep + 1 < r.coords.length) {
        const deg = bearingDeg(cur[0], cur[1], r.coords[simStep + 1][0], r.coords[simStep + 1][1]);
        const arrow = document.getElementById('simArrow');
        if (arrow) arrow.style.transform = `rotate(${deg}deg)`;
      }
      simStep++;
    }, 320);
  }

  function stopSimDrive() {
    if (simTimer) {
      clearInterval(simTimer);
      simTimer = null;
    }
    if (simMarker && mapCtrl.map.hasLayer(simMarker)) {
      mapCtrl.map.removeLayer(simMarker);
      simMarker = null;
    }
    const btn = document.getElementById('btnSimDrive');
    if (btn) {
      btn.classList.remove('running');
      btn.textContent = '▶️ Mô phỏng lái xe';
    }
    const rainBtn = document.getElementById('btnInjectRain');
    if (rainBtn) rainBtn.style.display = 'none';
  }

  async function injectSuddenRainPonr() {
    const r = routeList[selectedIdx];
    if (!r) return;
    const s = getSimParams();
    const progressRatio = Math.min(0.9, simStep / Math.max(1, r.coords.length - 1));
    const resp = await fetch('/api/dev/safety-buffer', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        orig: endpoints.origin.key || 'map',
        dest: endpoints.dest.key || 'map',
        orig_lat: endpoints.origin.lat,
        orig_lon: endpoints.origin.lon,
        dest_lat: endpoints.dest.lat,
        dest_lon: endpoints.dest.lon,
        date: s.dateVal,
        time: s.timeVal,
        veh: s.tier,
        tier: s.tier,
        custom_h: s.hSafeM,
        rain_surge_mm_h: 120,
        surge_pre_min: 30,
        progress_ratio: progressRatio,
        edges: r.edges || [],
        arrival_times: r.arrival_times || [],
      }),
    });
    const res = await resp.json();
    showToast(`⚡ M5 ${res.alert_level}: ${res.message_vi || 'Đã bơm mưa +120 mm/h!'}`, 5500);
    document.getElementById('sliderRainSurge').value = '120';
    document.getElementById('rainSurgeLabel').textContent = '120 mm/h';
    await runDevRouting();
  }

  async function injectDevFloodAt(lat, lon) {
    const depthCm = Number(document.getElementById('devFloodDepthInput').value || 40);
    const official = document.getElementById('chkDevOfficial').checked;
    const resp = await fetch('/api/dev/hazards', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        street: `Điểm ngập mô phỏng (${lat.toFixed(4)}, ${lon.toFixed(4)})`,
        hazard_type: 'FLOOD',
        depth_cm: depthCm,
        lat,
        lon,
        is_official: official,
        sim_session_id: simSessionId,
      }),
    });
    const data = await resp.json();
    showToast(`🧪 Đã thêm ngập ${data.depth_cm} cm vào sandbox ${simSessionId} (${data.verified ? 'verified' : 'pending'})`);
    await runDevRouting();
  }

  async function injectMockRss() {
    const resp = await fetch('/api/dev/rss-mock', { credentials: 'include' });
    const data = await resp.json();
    for (const a of data.articles || []) {
      await fetch('/api/dev/hazards', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          street: a.street,
          hazard_type: 'FLOOD',
          depth_cm: a.depth_cm,
          lat: a.lat,
          lon: a.lon,
          is_official: true,
          sim_session_id: simSessionId,
        }),
      });
    }
    showToast(`📰 Đã nạp ${(data.articles || []).length} tin ngập mẫu vào sandbox Dev (Prod không bị ảnh hưởng)!`);
    await runDevRouting();
  }

  async function resetSandbox() {
    const resp = await fetch(`/api/dev/session/${encodeURIComponent(simSessionId)}`, {
      method: 'DELETE',
      credentials: 'include',
    });
    const data = await resp.json();
    document.getElementById('sliderRainSurge').value = '0';
    document.getElementById('rainSurgeLabel').textContent = '0 mm/h';
    showToast(`🧹 Đã xóa ${data.cleared_hazards} điểm ngập giả trong sandbox ${simSessionId}`);
    await runDevRouting();
  }

  async function openDevAdvisor() {
    const modal = document.getElementById('devAdvisorModal');
    const body = document.getElementById('devAdvisorBody');
    modal.style.display = 'flex';
    body.innerHTML = '<div style="font-size:0.8rem;color:#64748b">Đang chạy mô phỏng cửa sổ khởi hành kịch bản...</div>';
    const s = getSimParams();
    const params = new URLSearchParams({
      date: s.dateVal,
      time: s.timeVal,
      veh: s.tier,
      tier: s.tier,
      custom_h: String(s.hSafeM),
      sim_session_id: simSessionId,
    });
    buildEndpointParams(params);
    const resp = await fetch('/api/dev/departure-advisor?' + params.toString(), { credentials: 'include' });
    const data = await resp.json();
    body.innerHTML =
      `<div style="font-size:0.8rem;font-weight:700;color:#059669;margin-bottom:6px">⭐ ${escapeHtml(data.recommendation || '')}</div>` +
      (data.slots || [])
        .map(
          (slot) => `<button type="button" class="dropdown-item" data-dev-slot="${escapeHtml(slot.time)}" style="border:1px solid ${
            slot.is_golden ? '#86efac' : '#e2e8f0'
          };background:${slot.is_golden ? '#f0fdf4' : '#f8fafc'};margin-bottom:5px;flex-direction:row;justify-content:space-between">
            <span><strong>${escapeHtml(slot.time)}</strong> · Triều ${slot.tide_m ?? '—'}m</span>
            <span>ETA <strong>${slot.eta_minutes}p</strong> · Ngập <strong>${slot.max_flood_cm} cm</strong></span>
          </button>`
        )
        .join('');
    body.querySelectorAll('[data-dev-slot]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.getElementById('devTime').value = btn.getAttribute('data-dev-slot');
        modal.style.display = 'none';
        runDevRouting();
      });
    });
  }

  function bindEvents() {
    document.getElementById('simSessionBadge').textContent = simSessionId;
    document.getElementById('btnTogglePanel').addEventListener('click', () => {
      document.getElementById('sidebarPanel').classList.toggle('collapsed');
    });
    document.getElementById('btnRunDevRoute').addEventListener('click', runDevRouting);
    document.getElementById('btnResetSandbox').addEventListener('click', resetSandbox);
    document.getElementById('btnInjectMockRss').addEventListener('click', injectMockRss);
    document.getElementById('btnDevAdvisor').addEventListener('click', openDevAdvisor);
    document.getElementById('btnTriggerIngestion').addEventListener('click', async () => {
      showToast('⏳ Đang chạy 1 vòng thu thập dữ liệu thật (Open-Meteo + RSS + TTL)...');
      const r = await fetch('/api/dev/ingestion/run', { method: 'POST', credentials: 'include' });
      const d = await r.json();
      showToast(`✅ Đã dọn ${d.purged_expired} hết hạn · Weather: ${d.weather_status}`);
    });
    document.getElementById('btnToggleFloodLayer').addEventListener('click', (e) => {
      floodVisible = !floodVisible;
      e.currentTarget.classList.toggle('active', floodVisible);
      mapCtrl.setFloodVisible(floodVisible);
    });

    // What-If Sliders (debounced live reroute)
    let sliderTimer = null;
    const onSlider = () => {
      document.getElementById('hSafeLabel').textContent = `${document.getElementById('sliderHSafe').value} cm`;
      document.getElementById('rainSurgeLabel').textContent = `${document.getElementById('sliderRainSurge').value} mm/h`;
      clearTimeout(sliderTimer);
      sliderTimer = setTimeout(runDevRouting, 220);
    };
    document.getElementById('sliderHSafe').addEventListener('input', onSlider);
    document.getElementById('sliderRainSurge').addEventListener('input', onSlider);
    ['devDate', 'devTime', 'chkDemoScenario', 'chkIncludeProd'].forEach((id) => {
      document.getElementById(id).addEventListener('change', runDevRouting);
    });

    // Pin modes
    ['origin', 'dest'].forEach((role) => {
      document.getElementById(role + 'PinBtn').addEventListener('click', () => {
        pickingMode = pickingMode === role ? null : role;
        document.getElementById('map').classList.toggle('picking-point', Boolean(pickingMode));
        showToast(pickingMode ? `Chạm bản đồ để đặt ${role === 'origin' ? 'điểm đi' : 'điểm đến'}` : 'Đã hủy');
      });
    });
    document.getElementById('btnDropSimFlood').addEventListener('click', () => {
      pickingMode = pickingMode === 'sim_flood' ? null : 'sim_flood';
      document.getElementById('map').classList.toggle('picking-point', Boolean(pickingMode));
      showToast(pickingMode ? '🌊 Chạm lên bản đồ để thả điểm ngập giả vào sandbox Dev!' : 'Đã tắt chế độ thả ngập');
    });

    // Drive simulation & sudden rain PONR
    document.getElementById('btnSimDrive').addEventListener('click', () => {
      if (simTimer) stopSimDrive();
      else startSimDrive();
    });
    document.getElementById('btnInjectRain').addEventListener('click', injectSuddenRainPonr);

    document.querySelectorAll('[data-close-modal]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.getElementById(btn.getAttribute('data-close-modal')).style.display = 'none';
      });
    });
  }

  window.addEventListener('DOMContentLoaded', () => {
    mapCtrl = createController('map');
    mapCtrl.map.on('click', (e) => {
      if (!pickingMode) return;
      const mode = pickingMode;
      pickingMode = null;
      document.getElementById('map').classList.remove('picking-point');
      if (mode === 'sim_flood') {
        injectDevFloodAt(e.latlng.lat, e.latlng.lng);
      } else {
        endpoints[mode] = {
          key: 'map',
          label: `${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)}`,
          lat: e.latlng.lat,
          lon: e.latlng.lng,
        };
        document.getElementById(mode + 'Input').value = endpoints[mode].label;
        runDevRouting();
      }
    });

    Geo.attachAutocomplete({
      inputEl: document.getElementById('originInput'),
      dropdownEl: document.getElementById('originDropdown'),
      onSelect: (p) => {
        endpoints.origin = { key: p.key || 'map', label: p.label, lat: p.lat, lon: p.lon };
        runDevRouting();
      },
    });
    Geo.attachAutocomplete({
      inputEl: document.getElementById('destInput'),
      dropdownEl: document.getElementById('destDropdown'),
      onSelect: (p) => {
        endpoints.dest = { key: p.key || 'map', label: p.label, lat: p.lat, lon: p.lon };
        runDevRouting();
      },
    });

    bindEvents();
    runDevRouting();
  });
})();
