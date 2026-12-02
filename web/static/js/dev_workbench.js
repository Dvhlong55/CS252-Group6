/* SmartRoute Dev Simulation Workbench (Synced with User Session) */
(function () {
  const { escapeHtml, showToast, createController, bearingDeg } = window.SmartRouteMap;
  const Geo = window.SmartRouteGeocoder;

  let mapCtrl = null;
  let simSessionId = 'dev_' + Math.random().toString(36).slice(2, 8);
  let pickingMode = null; // 'origin' | 'dest' | 'sim_flood'
  let routeList = [];
  let selectedIdx = 0;
  let floodVisible = true;
  let publishingRain = false;
  let lastSharedSig = null;

  // Simulated Drive state
  let simTimer = null;
  let simMarker = null;
  let simStep = 0;

  async function publishSharedRain(intensity) {
    const val = Math.max(0, Math.min(300, Number(intensity) || 0));
    publishingRain = true;
    try {
      const resp = await fetch('/api/dev/shared-rain', {
        method: 'PUT',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ intensity: val }),
      });
      if (!resp.ok) throw new Error(String(resp.status));
    } catch (err) {
      showToast('⚠️ Không đồng bộ được mưa sang User: ' + err.message);
    } finally {
      publishingRain = false;
    }
  }

  async function syncSharedConditionsFromServer({ rerouteOnChange = false } = {}) {
    if (publishingRain || document.hidden) return;
    try {
      const resp = await fetch('/api/shared-conditions', { cache: 'no-store' });
      if (!resp.ok) return;
      const state = await resp.json();
      const serverRain = Math.max(0, Math.min(300, Number(state.rain_surge_mm_h) || 0));
      const sig = JSON.stringify({
        rain: serverRain,
        floods: state.verified_floods || [],
      });
      const changed = lastSharedSig !== null && lastSharedSig !== sig;
      lastSharedSig = sig;
      const slider = document.getElementById('sliderRainSurge');
      const label = document.getElementById('rainSurgeLabel');
      if (slider && Number(slider.value) !== serverRain) {
        slider.value = String(serverRain);
        if (label) label.textContent = `${serverRain} mm/h`;
      }
      if (rerouteOnChange && changed && !simTimer) {
        await runDevRouting();
      }
    } catch (err) {
      console.debug('Shared conditions sync unavailable', err);
    }
  }

  const endpoints = {
    origin: { key: 'hang_xanh', label: 'Ngã tư Hàng Xanh', lat: 10.8016, lon: 106.7115 },
    dest: { key: 'ftu2', label: 'ĐH Ngoại Thương CS2', lat: 10.8048, lon: 106.7176 },
  };

  function getSimParams() {
    const hSafeCm = Number(document.getElementById('sliderHSafe').value || 20);
    const rainSurge = Number(document.getElementById('sliderRainSurge').value || 0);
    const nowParts = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
    }).formatToParts(new Date()).map(p => [p.type, p.value]));
    const dateEl = document.getElementById('devDate');
    const timeEl = document.getElementById('devTime');
    if (dateEl && !dateEl.value) dateEl.value = `${nowParts.year}-${nowParts.month}-${nowParts.day}`;
    if (timeEl && !timeEl.value) timeEl.value = `${nowParts.hour}:${nowParts.minute}`;
    const dateVal = (dateEl && dateEl.value) || `${nowParts.year}-${nowParts.month}-${nowParts.day}`;
    const timeVal = (timeEl && timeEl.value) || `${nowParts.hour}:${nowParts.minute}`;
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
        <div class="metric-cell"><label>Đồ thị định tuyến</label><strong>${info.graph_nodes.toLocaleString()} nút · ${info.graph_edges.toLocaleString()} cạnh</strong></div>
        <div class="metric-cell"><label>Cạnh cắt tỉa (W = +∞)</label><strong style="color:#dc2626">${info.pruned_edges_safety_gate} / ${info.active_wet_edges} cạnh ướt</strong></div>
        <div class="metric-cell"><label>Độ trễ tìm đường</label><strong>${data.latency_ms} ms</strong></div>
        <div class="metric-cell"><label>Đổi tuyến né ngập</label><strong>${info.rerouted_vs_dry_baseline ? 'CÓ (Rerouted)' : 'KHÔNG'}</strong></div>
      </div>
    `;
  }

  function clearPonrOverlay() {
    if (mapCtrl && mapCtrl.ponrLayer) mapCtrl.ponrLayer.clearLayers();
    const card = document.getElementById('ponrStatusCard');
    if (card) card.style.display = 'none';
  }

  function renderPonrOverlay(ponr) {
    clearPonrOverlay();
    if (!ponr || !['OK', 'DEGRADED_DATA'].includes(ponr.status) || !mapCtrl) return;

    const layer = mapCtrl.ponrLayer;
    const branches = Array.isArray(ponr.escape_branches) ? ponr.escape_branches : [];

    // 1. Escape branches (bright emerald dashed polylines)
    branches.forEach((b, i) => {
      if (!b.coords || b.coords.length < 2) return;
      const poly = L.polyline(b.coords, {
        color: '#10b981',
        weight: 5.5,
        opacity: 0.95,
        dashArray: '8, 6',
      }).addTo(layer);
      poly.bindPopup(
        `<div style="font-size:12px;line-height:1.45">
          <strong style="color:#059669">↪ Nhánh thoát hiểm #${i + 1}</strong><br/>
          Edge ID: <code>${escapeHtml(b.edge_id)}</code>
        </div>`
      );
    });

    // 2. Decision node (teal PONR decision intersection)
    if (Array.isArray(ponr.decision_point) && ponr.decision_point.length === 2) {
      L.circleMarker(ponr.decision_point, {
        radius: 9,
        color: '#0f766e',
        fillColor: '#14b8a6',
        fillOpacity: 0.9,
        weight: 2.5,
      }).addTo(layer);
      const decIcon = L.divIcon({
        className: 'route-callout-wrap',
        iconSize: [0, 0],
        html: `<div class="route-callout" style="background:#0f766e;border-color:#115e59;color:#fff;font-size:0.72rem;font-weight:700">
          ↪ Ngã tư thoát hiểm (PONR)${ponr.decision_window_s != null ? ` · còn ${Math.round(ponr.decision_window_s)}s` : ''}
        </div>`,
      });
      L.marker(ponr.decision_point, { icon: decIcon, zIndexOffset: 950 })
        .bindPopup(
          `<div style="font-size:12px;line-height:1.45">
            <strong style="color:#0f766e">↪ Ngã tư quyết định thoát hiểm (PONR)</strong><br/>
            Node ID: <code>${escapeHtml(ponr.decision_node_id)}</code><br/>
            Khoảng cách: ${ponr.distance_to_decision_node_m != null ? ponr.distance_to_decision_node_m + ' m' : 'N/A'}<br/>
            Số nhánh thoát: <strong>${branches.length}</strong>
          </div>`
        )
        .addTo(layer);
    }

    // 3. First threat edge midpoint (red danger zone + badge)
    if (Array.isArray(ponr.threat_point) && ponr.threat_point.length === 2) {
      const isCrit = ponr.alert_level === 'CRITICAL' || ponr.point_of_no_return;
      const stroke = isCrit ? '#dc2626' : '#ea580c';
      L.circle(ponr.threat_point, {
        radius: 58,
        color: stroke,
        fillColor: isCrit ? '#ef4444' : '#f97316',
        fillOpacity: 0.25,
        weight: 2.5,
      }).addTo(layer);
      const threatIcon = L.divIcon({
        className: 'route-callout-wrap',
        iconSize: [0, 0],
        html: `<div class="route-callout active danger" style="background:${stroke};border-color:#991b1b;font-size:0.72rem;font-weight:800">
          ⚡ ${escapeHtml(ponr.alert_level)} · Ngập chặn phía trước
        </div>`,
      });
      L.marker(ponr.threat_point, { icon: threatIcon, zIndexOffset: 980 })
        .bindPopup(
          `<div style="font-size:12px;line-height:1.45">
            <strong style="color:${stroke}">⚡ Cảnh báo M5 Safety Buffer (${escapeHtml(ponr.alert_level)})</strong><br/>
            ${escapeHtml(ponr.message_vi || '')}<br/>
            Đệm an toàn nhỏ nhất: <strong>${ponr.min_safety_buffer_s != null ? ponr.min_safety_buffer_s + ' s' : 'N/A'}</strong><br/>
            Tốc độ nước dâng: <strong>${ponr.max_dh_dt_cm_per_min != null ? ponr.max_dh_dt_cm_per_min + ' cm/phút' : 'N/A'}</strong>
          </div>`
        )
        .addTo(layer);
    }

    // 4. Compact PONR summary card in sidebar
    const card = document.getElementById('ponrStatusCard');
    if (card) {
      const level = String(ponr.alert_level || 'SAFE');
      const isDanger = level === 'CRITICAL' || level === 'WARNING' || ponr.point_of_no_return;
      card.style.display = 'flex';
      const unknown = Boolean(ponr.flood_coverage?.message_vi);
      card.style.background = isDanger ? '#fef2f2' : unknown ? '#fffbeb' : '#f0fdf4';
      card.style.borderColor = isDanger ? '#fca5a5' : unknown ? '#fcd34d' : '#86efac';
      card.innerHTML = `
        <div style="font-weight:800;color:${isDanger ? '#991b1b' : '#166534'}">
          ⚡ M5 PONR Simulation · ${escapeHtml(level)}${ponr.point_of_no_return ? ' (ĐÃ QUA PONR)' : ''}
        </div>
        <div style="font-size:0.74rem;color:#334155">${escapeHtml(ponr.message_vi || '')}</div>
        <div class="metric-grid">
          <div class="metric-cell"><label>Đệm an toàn (min)</label><strong>${ponr.min_safety_buffer_s != null ? Math.round(ponr.min_safety_buffer_s) + ' giây' : unknown ? 'Chưa xác định' : 'An toàn'}</strong></div>
          <div class="metric-cell"><label>Nhánh thoát hiểm</label><strong style="color:#059669">${branches.length} nhánh</strong></div>
        </div>
      `;
    }
  }

  function selectRoute(idx) {
    if (!routeList[idx]) return;
    selectedIdx = idx;
    const r = routeList[idx];
    mapCtrl.renderRoutes(routeList, selectedIdx, selectRoute);
    mapCtrl.renderBreakdownCard(document.getElementById('routeBreakdownCard'), r, { compact: true });
    document.getElementById('etaValue').textContent = `${r.eta_minutes} phút`;
    document.getElementById('etaValue').style.color = r.blocked ? '#dc2626' : r.flood_coverage?.message_vi ? '#92400e' : '#059669';
    document.getElementById('etaSub').textContent = `${(r.distance_m / 1000).toFixed(2)} km · ${r.label}`;
    document.getElementById('btnSimDrive').disabled = Boolean(r.blocked);
    const rainBtn = document.getElementById('btnInjectRain');
    if (rainBtn) rainBtn.disabled = false;
  }

  async function runDevRouting(opts = {}) {
    stopSimDrive();
    if (!opts.keepPonr) clearPonrOverlay();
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
      include_prod: String(s.includeProd),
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
    if (prov) {
      const wf = data.weather_forecast || {};
      prov.className = 'provenance-card sim';
      prov.innerHTML = `
        <div><strong>🧪 DEV SIMULATION (${escapeHtml(s.dateVal)} ${escapeHtml(s.timeVal)})</strong> · Sandbox: <code>${escapeHtml(simSessionId)}</code></div>
        <div>Triều: <strong>${wf.tide_level_m ?? '—'} m</strong> · Mưa: <strong>${wf.rainfall_1h_mm ?? 0} mm</strong> (+${s.rainSurge} mm/h surge) · C_drain: <strong>${wf.effective_drainage_mm_h ?? '—'} mm/h</strong></div>
      `;
    }

    mapCtrl.renderVerifiedHazards(data.verified_floods || []);

    if (data.status === 'NO_SAFE_ROUTE' || !data.coords || data.coords.length < 2) {
      routeList = [];
      mapCtrl.routeLayer.clearLayers();
      document.getElementById('routeBreakdownCard').style.display = 'none';
      renderAlgoInspector(null);
      document.getElementById('etaValue').textContent = 'NO_SAFE_ROUTE';
      document.getElementById('etaValue').style.color = '#dc2626';
      document.getElementById('etaSub').textContent = data.explanation || 'Mọi tuyến đều vượt ngưỡng chịu ngập H_safe.';
      document.getElementById('btnSimDrive').disabled = true;
      const rainBtn = document.getElementById('btnInjectRain');
      if (rainBtn) rainBtn.disabled = true;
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
    const rainBtn = document.getElementById('btnInjectRain');
    if (rainBtn) rainBtn.style.display = 'inline-flex';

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
  }

  async function injectSuddenRainPonr() {
    const r = routeList[selectedIdx] || routeList[0];
    if (!r) {
      showToast('⚠️ Hãy chạy định tuyến trước khi bơm mưa PONR.');
      return;
    }
    const s = getSimParams();
    const surgeMmH = Math.max(120, s.rainSurge);
    const progressRatio = simTimer ? Math.min(0.9, simStep / Math.max(1, r.coords.length - 1)) : 0.15;
    const btn = document.getElementById('btnInjectRain');
    if (btn) btn.disabled = true;
    try {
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
          rain_surge_mm_h: surgeMmH,
          surge_pre_min: 30,
          progress_ratio: progressRatio,
          edges: r.edges || [],
          arrival_times: r.arrival_times || [],
        }),
      });
      const res = await resp.json();
      if (!resp.ok || !['OK', 'DEGRADED_DATA'].includes(res.status)) {
        showToast(`⚠️ Không đánh giá được PONR: ${res.error || res.detail || 'Lỗi máy chủ'}`);
        return;
      }
      showToast(`⚡ M5 ${res.alert_level}: ${res.message_vi || `Đã bơm mưa +${surgeMmH} mm/h (đồng bộ sang User)!`}`, 5500);
      document.getElementById('sliderRainSurge').value = String(surgeMmH);
      document.getElementById('rainSurgeLabel').textContent = `${surgeMmH} mm/h`;
      await publishSharedRain(surgeMmH);
      await runDevRouting({ keepPonr: true });
      renderPonrOverlay(res);
    } finally {
      if (btn && routeList.length) btn.disabled = false;
    }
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
        share_with_user: true,
      }),
    });
    const data = await resp.json();
    showToast(`🌊 Đã thả điểm ngập ${data.depth_cm} cm (đồng bộ sang User · ${data.verified ? 'verified' : 'pending'})`);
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
          share_with_user: true,
        }),
      });
    }
    showToast(`📰 Đã nạp ${(data.articles || []).length} tin ngập mẫu (đã đồng bộ sang User)!`);
    await runDevRouting();
  }

  async function resetSandbox() {
    clearPonrOverlay();
    const resp = await fetch(`/api/dev/session/${encodeURIComponent(simSessionId)}?include_shared=true`, {
      method: 'DELETE',
      credentials: 'include',
    });
    const data = await resp.json();
    document.getElementById('sliderRainSurge').value = '0';
    document.getElementById('rainSurgeLabel').textContent = '0 mm/h';
    showToast(`🧹 Đã xóa ${data.cleared_hazards} điểm ngập mô phỏng & tắt mưa (đồng bộ cả User)`);
    await syncSharedConditionsFromServer({ rerouteOnChange: false });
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
      include_prod: String(s.includeProd),
      rain_surge_mm_h: String(s.rainSurge),
    });
    buildEndpointParams(params);
    const resp = await fetch('/api/dev/departure-advisor?' + params.toString(), { credentials: 'include' });
    const data = await resp.json();
    body.innerHTML =
      `<div style="font-size:0.8rem;font-weight:700;color:#059669;margin-bottom:6px">⭐ ${escapeHtml(data.recommendation || '')}</div>` +
      (data.slots || [])
        .map(
          (slot) => `<button type="button" class="dropdown-item" data-dev-slot="${escapeHtml(slot.time)}" style="border:1px solid ${
            slot.is_golden && !slot.flood_coverage?.message_vi ? '#86efac' : '#e2e8f0'
          };background:#f8fafc;margin-bottom:5px;flex-direction:row;justify-content:space-between">
            <span><strong>${escapeHtml(slot.time)}</strong> · Triều ${slot.tide_m ?? '—'}m</span>
            <span>ETA <strong>${slot.eta_minutes == null ? '—' : slot.eta_minutes + 'p'}</strong> · ${slot.flood_coverage?.message_vi ? escapeHtml(slot.flood_coverage.message_vi) : `Ngập ${slot.max_flood_cm} cm`}</span>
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
    const ingBtn = document.getElementById('btnTriggerIngestion');
    if (ingBtn) {
      ingBtn.addEventListener('click', async () => {
        showToast('⏳ Đang chạy 1 vòng thu thập dữ liệu thật (Open-Meteo + RSS + TTL)...');
        const r = await fetch('/api/dev/ingestion/run', { method: 'POST', credentials: 'include' });
        const d = await r.json();
        showToast(`✅ Đã dọn ${d.purged_expired} hết hạn · Weather: ${d.weather_status}`);
      });
    }
    document.getElementById('btnToggleFloodLayer').addEventListener('click', (e) => {
      floodVisible = !floodVisible;
      e.currentTarget.classList.toggle('active', floodVisible);
      mapCtrl.setFloodVisible(floodVisible);
    });

    // What-If Sliders (debounced live reroute; rain surge syncs to User sessions)
    let hSafeTimer = null;
    let rainTimer = null;
    document.getElementById('sliderHSafe').addEventListener('input', () => {
      document.getElementById('hSafeLabel').textContent = `${document.getElementById('sliderHSafe').value} cm`;
      clearTimeout(hSafeTimer);
      hSafeTimer = setTimeout(runDevRouting, 220);
    });
    document.getElementById('sliderRainSurge').addEventListener('input', () => {
      const val = Number(document.getElementById('sliderRainSurge').value || 0);
      document.getElementById('rainSurgeLabel').textContent = `${val} mm/h`;
      clearTimeout(rainTimer);
      rainTimer = setTimeout(async () => {
        await publishSharedRain(val);
        await runDevRouting();
      }, 260);
    });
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
    const rainBtn = document.getElementById('btnInjectRain');
    if (rainBtn) rainBtn.addEventListener('click', injectSuddenRainPonr);

    document.querySelectorAll('[data-close-modal]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.getElementById(btn.getAttribute('data-close-modal')).style.display = 'none';
      });
    });
    document.querySelectorAll('.modal-backdrop').forEach((backdrop) => {
      backdrop.addEventListener('click', (e) => {
        if (e.target === backdrop) backdrop.style.display = 'none';
      });
    });
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape') return;
      if (pickingMode) {
        pickingMode = null;
        document.getElementById('map').classList.remove('picking-point');
        showToast('Đã hủy chọn điểm trên bản đồ');
        return;
      }
      document.querySelectorAll('.modal-backdrop').forEach((m) => {
        if (m.style.display === 'flex') m.style.display = 'none';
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
    syncSharedConditionsFromServer({ rerouteOnChange: false }).finally(() => {
      runDevRouting();
    });
    setInterval(() => syncSharedConditionsFromServer({ rerouteOnChange: true }), 5000);
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) syncSharedConditionsFromServer({ rerouteOnChange: true });
    });
  });
})();
