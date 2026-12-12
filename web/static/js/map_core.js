/* Shared Leaflet map core, 5km flood overlay, route rendering, and Cost Breakdown UI */
window.SmartRouteMap = (function () {
  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function floodColor(depthCm, hSafeCm = 20) {
    const limitCm = Number.isFinite(hSafeCm) && hSafeCm > 0 ? hSafeCm : 20;
    if (depthCm >= Math.max(40, limitCm * 1.5)) return '#7f1d1d';
    if (depthCm >= limitCm) return '#ef4444';
    if (depthCm >= Math.max(5, limitCm * 0.5)) return '#f97316';
    if (depthCm >= 1) return '#eab308';
    return '#16a34a';
  }

  function distanceM(lat1, lon1, lat2, lon2) {
    const R = 6371000;
    const dLat = ((lat2 - lat1) * Math.PI) / 180;
    const dLon = ((lon2 - lon1) * Math.PI) / 180;
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos((lat1 * Math.PI) / 180) *
        Math.cos((lat2 * Math.PI) / 180) *
        Math.sin(dLon / 2) ** 2;
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function bearingDeg(lat1, lon1, lat2, lon2) {
    const p1 = (lat1 * Math.PI) / 180;
    const p2 = (lat2 * Math.PI) / 180;
    const dl = ((lon2 - lon1) * Math.PI) / 180;
    const y = Math.sin(dl) * Math.cos(p2);
    const x = Math.cos(p1) * Math.sin(p2) - Math.sin(p1) * Math.cos(p2) * Math.cos(dl);
    return ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360;
  }

  function showToast(msg, ms = 3200) {
    const el = document.getElementById('toastBox');
    if (!el) return;
    el.textContent = msg;
    el.style.display = 'block';
    clearTimeout(el._timer);
    if (ms > 0) {
      el._timer = setTimeout(() => {
        el.style.display = 'none';
      }, ms);
    }
  }

  function createController(mapElId) {
    if (typeof window.L === 'undefined') {
      showToast('⚠️ Không tải được thư viện bản đồ Leaflet. Hãy kiểm tra server http://127.0.0.1:8000/.', 8000);
      throw new Error('Leaflet (window.L) not loaded');
    }

    // City-wide routing area (HCMC urban core + Thu Duc); /api/v1/routing/area refines it.
    const map = L.map(mapElId, { zoomControl: false }).setView([10.7900, 106.7000], 12);
    L.control.zoom({ position: 'bottomright' }).addTo(map);
    if (window.fetch) {
      fetch('/api/v1/routing/area')
        .then((r) => (r.ok ? r.json() : null))
        .then((area) => {
          // Only recentre if the user has not moved the map yet.
          if (area && Array.isArray(area.map_center) && !map._smartrouteMoved) {
            map.setView(area.map_center, area.map_zoom || 12);
          }
        })
        .catch(() => {});
      map.once('movestart', () => { map._smartrouteMoved = true; });
    }

    // Primary free OpenStreetMap DE tile layer (no API key) with fallback to standard OSM
    let switchedFallback = false;
    const primaryTiles = L.tileLayer(
      'https://tile.openstreetmap.de/{z}/{x}/{y}.png',
      {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap contributors',
      }
    ).addTo(map);

    let tileErrCount = 0;
    primaryTiles.on('tileerror', () => {
      tileErrCount += 1;
      if (!switchedFallback && tileErrCount >= 3) {
        switchedFallback = true;
        map.removeLayer(primaryTiles);
        const backup = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
          maxZoom: 19,
          attribution: '&copy; OpenStreetMap contributors',
        }).addTo(map);
        backup.once('tileerror', async () => {
          try {
            const response = await fetch('/api/v1/offline-graph');
            if (!response.ok) return;
            const graph = await response.json();
            // Render the existing pilot cartography beneath any raster tiles that do load.
            const pane = map.createPane('pilotRoadBase');
            pane.style.zIndex = '195';
            pane.style.pointerEvents = 'none';
            const roads = graph.edges.map(([u, v, , , , , mids]) => [
              graph.nodes[u], ...(mids || []), graph.nodes[v],
            ]);
            L.polyline(roads, {pane:'pilotRoadBase', renderer:L.canvas({pane:'pilotRoadBase'}),
              interactive:false, color:'#839088', weight:1, opacity:0.75}).addTo(map);
            map.attributionControl.addAttribution('Mạng đường ngoại tuyến: Bình Thạnh');
          } catch {
            showToast('Không tải được bản đồ nền ngoại tuyến Bình Thạnh.');
          }
        });
      }
    });

    // Ensure map dimensions always match viewport after CSS layout settles
    setTimeout(() => map.invalidateSize(), 120);
    setTimeout(() => map.invalidateSize(), 500);
    window.addEventListener('resize', () => map.invalidateSize());

    const canvasRenderer = L.canvas({ padding: 0.5 });
    const floodLayer = L.layerGroup().addTo(map);
    const hazardLayer = L.layerGroup().addTo(map);
    const routeLayer = L.layerGroup().addTo(map);
    const ponrLayer = L.layerGroup().addTo(map);

    let floodVisible = true;
    let lastFloodData = null;

    function renderFloodMap(data) {
      lastFloodData = data;
      floodLayer.clearLayers();
      if (!floodVisible || !data || !Array.isArray(data.segments)) return;
      if (data.center) {
        L.circle([data.center.lat, data.center.lon], {
          radius: data.radius_m || 5000,
          color: '#2563eb',
          weight: 1.2,
          dashArray: '6, 6',
          fill: false,
          opacity: 0.35,
          interactive: false,
          renderer: canvasRenderer,
        }).addTo(floodLayer);
      }
      const hSafeCm = data.h_safe_cm != null ? data.h_safe_cm : 20;
      data.segments.forEach((seg) => {
        if (!seg.coords || seg.coords.length < 2) return;
        const c = floodColor(seg.depth_cm, hSafeCm);
        const poly = L.polyline(seg.coords, {
          renderer: canvasRenderer,
          color: c,
          weight: seg.depth_cm >= hSafeCm ? 5 : 3.5,
          opacity: 0.85,
        }).addTo(floodLayer);
        poly.bindPopup(
          `<div style="font-size:12px;line-height:1.45">
            <strong>${escapeHtml(seg.name)}</strong><br/>
            Mức ngập: <strong style="color:${c}">${seg.depth_cm} cm</strong><br/>
            Trạng thái: ${seg.passable ? '<span style="color:#059669">Đi được</span>' : '<span style="color:#dc2626">Vượt ngưỡng xe</span>'}<br/>
            Cao độ FABDEM: ${seg.elev_m != null ? seg.elev_m + ' m' : 'N/A'}
          </div>`
        );
      });
    }

    function setFloodVisible(visible) {
      floodVisible = visible;
      if (floodVisible) renderFloodMap(lastFloodData);
      else floodLayer.clearLayers();
    }

    function renderVerifiedHazards(floods) {
      hazardLayer.clearLayers();
      (floods || []).forEach((h) => {
        const depthCm = Math.round(h.depthCm ?? h.depth_cm ?? 0);
        const radius = h.radiusM || 80;
        L.circle([h.lat, h.lon], {
          radius,
          color: '#dc2626',
          fillColor: '#ef4444',
          fillOpacity: 0.28,
          weight: 2,
        }).addTo(hazardLayer);
        const icon = L.divIcon({
          className: 'hazard-pin',
          iconAnchor: [40, 12],
          html: `<span style="background:#dc2626;color:#fff;padding:3px 7px;border-radius:10px;font-size:11px;font-weight:700;white-space:nowrap">⚠️ Ngập ${depthCm} cm</span>`,
        });
        L.marker([h.lat, h.lon], { icon }).addTo(hazardLayer);
      });
    }

    function renderOriginOnly(lat, lon, opts = {}) {
      routeLayer.clearLayers();
      if (!Number.isFinite(Number(lat)) || !Number.isFinite(Number(lon))) return;
      const pinA = L.divIcon({
        className: 'ab-pin',
        iconSize: [24, 24],
        iconAnchor: [12, 12],
        html: '<div style="width:24px;height:24px;border-radius:50%;background:#059669;color:#fff;border:2.5px solid #fff;font-size:11px;font-weight:800;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 6px rgba(0,0,0,.3)">A</div>',
      });
      L.marker([Number(lat), Number(lon)], { icon: pinA }).addTo(routeLayer);
      if (opts && opts.pan) {
        map.setView([Number(lat), Number(lon)], Math.max(map.getZoom(), 14), { animate: true });
      }
    }

    function renderRoutes(routeList, selectedIdx, onSelect) {
      routeLayer.clearLayers();
      if (!routeList || !routeList.length) return;
      const bounds = [];

      // Draw unselected comparison route first
      routeList.forEach((r, idx) => {
        if (!r.coords || r.coords.length < 2) return;
        r.coords.forEach((p) => bounds.push(p));
        const isSel = idx === selectedIdx;
        const color = r.blocked ? (isSel ? '#dc2626' : '#f87171') : (isSel ? '#2563eb' : '#93c5fd');
        const poly = L.polyline(r.coords, {
          color,
          weight: isSel ? 6 : 4.5,
          opacity: isSel ? 0.95 : 0.72,
          dashArray: r.blocked ? '8, 6' : null,
        }).addTo(routeLayer);
        poly.on('click', () => onSelect(idx));

        // Callout badge at midpoint
        const mid = r.coords[Math.floor(r.coords.length * (idx === 0 ? 0.45 : 0.58))];
        const badgeIcon = L.divIcon({
          className: 'route-callout-wrap',
          iconSize: [0, 0],
          html: `<div class="route-callout ${isSel ? 'active' : ''} ${r.blocked ? 'danger' : ''}">
            <div style="font-size:0.8rem;font-weight:800">${escapeHtml(r.eta_minutes)} phút</div>
            <div style="font-size:0.65rem">${escapeHtml(r.label)}</div>
          </div>`,
        });
        const marker = L.marker(mid, { icon: badgeIcon, zIndexOffset: isSel ? 600 : 400 }).addTo(routeLayer);
        marker.on('click', () => onSelect(idx));
      });

      const active = routeList[selectedIdx] || routeList[0];
      if (active && active.coords && active.coords.length >= 2) {
        const mkPin = (txt, bg) =>
          L.divIcon({
            className: 'ab-pin',
            iconSize: [24, 24],
            iconAnchor: [12, 12],
            html: `<div style="width:24px;height:24px;border-radius:50%;background:${bg};color:#fff;border:2.5px solid #fff;font-size:11px;font-weight:800;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 6px rgba(0,0,0,.3)">${txt}</div>`,
          });
        L.marker(active.coords[0], { icon: mkPin('A', '#059669') }).addTo(routeLayer);
        L.marker(active.coords[active.coords.length - 1], { icon: mkPin('B', '#dc2626') }).addTo(routeLayer);
      }

      if (bounds.length >= 2) {
        fitRouteBounds(bounds);
      }
    }

    function fitRouteBounds(bounds) {
      if (!bounds || bounds.length < 2) return;
      const size = map.getSize();
      const panel = document.getElementById('sidebarPanel');
      const bottom = document.querySelector('.bottom-bar');
      const panelRect = panel ? panel.getBoundingClientRect() : null;
      const bottomH = bottom ? bottom.getBoundingClientRect().height + 24 : 96;
      const isDesktop = size.x >= 720;
      const padLeft =
        isDesktop && panelRect && !panel.classList.contains('collapsed')
          ? Math.min(Math.round(panelRect.right + 24), Math.round(size.x * 0.48))
          : 28;
      const padTop = isDesktop ? 56 : Math.min(Math.round((panelRect?.bottom || 180) + 16), Math.round(size.y * 0.45));
      const padBottom = Math.min(Math.round(bottomH), Math.round(size.y * 0.35));
      map.fitBounds(L.latLngBounds(bounds), {
        paddingTopLeft: [padLeft, Math.max(24, padTop)],
        paddingBottomRight: [28, Math.max(28, padBottom)],
        maxZoom: 17,
        animate: false,
      });
    }

    function renderMultimodal(mm) {
      routeLayer.clearLayers();
      if (!mm || mm.mode !== 'multimodal' || !Array.isArray(mm.legs) || mm.legs.length < 2) return;
      const bounds = [];
      const [leg1, leg2] = mm.legs;
      if (Array.isArray(leg1?.coords) && leg1.coords.length >= 2) {
        leg1.coords.forEach((p) => bounds.push(p));
        L.polyline(leg1.coords, { color: '#2563eb', weight: 5.5, opacity: 0.92 }).addTo(routeLayer);
      }
      if (Array.isArray(leg2?.coords) && leg2.coords.length >= 2) {
        leg2.coords.forEach((p) => bounds.push(p));
        L.polyline(leg2.coords, { color: '#059669', weight: 5.5, opacity: 0.92, dashArray: '8, 6' }).addTo(routeLayer);
      }
      const mkPin = (txt, bg) =>
        L.divIcon({
          className: 'ab-pin',
          iconSize: [24, 24],
          iconAnchor: [12, 12],
          html: `<div style="width:24px;height:24px;border-radius:50%;background:${bg};color:#fff;border:2.5px solid #fff;font-size:11px;font-weight:800;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 6px rgba(0,0,0,.3)">${txt}</div>`,
        });
      if (leg1?.coords?.length) L.marker(leg1.coords[0], { icon: mkPin('A', '#059669') }).addTo(routeLayer);
      const hubPt = leg2?.coords?.[0] || leg1?.coords?.[leg1.coords.length - 1];
      if (hubPt) {
        const hubMarker = L.marker(hubPt, { icon: mkPin('H', '#7c3aed'), zIndexOffset: 700 }).addTo(routeLayer);
        const hubName = escapeHtml(mm.hub?.name || 'Điểm trung chuyển');
        const transferMin = Math.round((mm.hub?.transfer_s || 600) / 60);
        hubMarker.bindPopup(`<strong>🚌 ${hubName}</strong><br/>Chuyển sang phương tiện gầm cao (~${transferMin} phút)`).openPopup();
      }
      if (leg2?.coords?.length) L.marker(leg2.coords[leg2.coords.length - 1], { icon: mkPin('B', '#dc2626') }).addTo(routeLayer);
      fitRouteBounds(bounds);
    }

    function renderBreakdownCard(containerEl, routeData) {
      if (!containerEl) return;
      if (!routeData || !routeData.details) {
        containerEl.style.display = 'none';
        return;
      }
      const d = routeData.details;
      const warning = routeData.flood_coverage?.message_vi;
      const depth = warning
        ? (d.max_depth_cm > 0 ? `${d.max_depth_cm} cm trên các đoạn có dữ liệu` : 'Chưa xác định')
        : `${d.max_depth_cm ?? 0} cm`;
      const total = Math.max(1, (d.base_drive_s || 0) + (d.signal_s || 0) + (d.water_delay_s || 0));
      const pBase = Math.round(((d.base_drive_s || 0) / total) * 100);
      const pSig = Math.round(((d.signal_s || 0) / total) * 100);
      const pWater = Math.max(0, 100 - pBase - pSig);

      const u = routeData.uncertainty;
      const uncertHtml =
        u && u.h_p10_cm != null && u.h_p90_cm != null
          ? `<div style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:8px;padding:6px 8px;font-size:0.71rem;color:#1e3a8a">
               <strong>Biên độ tin cậy ngập (P10–P90):</strong> ${u.h_p10_cm} – ${u.h_p90_cm} cm (trung vị ${u.h_p50_cm} cm)
               ${u.tidal_depth_cm != null ? `<br/>Phân rã: Triều ${u.tidal_depth_cm} cm + Mưa đọng ${u.rain_ponding_cm ?? 0} cm` : ''}
             </div>`
          : '';

      const m5 = routeData.m5_safety;
      const m5Html = m5
        ? `<div class="metric-cell"><label>Đệm an toàn ngập</label><strong>${escapeHtml(m5.alert_level)} · ${
            m5.min_safety_buffer_s != null ? Math.round(m5.min_safety_buffer_s / 60) + ' phút' : warning ? 'Chưa xác định' : '> 2 giờ'
          }</strong></div>`
        : '';

      containerEl.style.display = 'flex';
      containerEl.innerHTML = `
        ${warning ? `<strong role="status" style="color:#92400e">${escapeHtml(warning)}</strong>` : ''}
        <div style="display:flex;justify-content:space-between;align-items:center">
          <strong>Phân rã chi phí tuyến đường</strong>
          <span style="color:#64748b;font-size:0.7rem">${d.edge_count} đoạn · ${routeData.latency_ms ?? '—'} ms</span>
        </div>
        <div class="stacked-bar" title="Base / Đèn đỏ / Nước cản">
          <div class="stacked-seg-base" style="width:${pBase}%"></div>
          <div class="stacked-seg-signal" style="width:${pSig}%"></div>
          <div class="stacked-seg-water" style="width:${pWater}%"></div>
        </div>
        <div class="breakdown-legend">
          <span><i class="dot-swatch" style="background:#3b82f6"></i>Chạy nền ${Math.round(d.base_drive_s || 0)}s</span>
          <span><i class="dot-swatch" style="background:#f59e0b"></i>Đèn tín hiệu (${d.signal_count}) ${Math.round(d.signal_s || 0)}s</span>
          <span><i class="dot-swatch" style="background:#ef4444"></i>Cản nước ${Math.round(d.water_delay_s || 0)}s</span>
        </div>
        <div class="metric-grid">
          <div class="metric-cell"><label>Ngập lớn nhất trên tuyến</label><strong>${depth}</strong></div>
          <div class="metric-cell"><label>Cao độ FABDEM</label><strong>${
            d.terrain_min_m != null ? `${d.terrain_min_m} – ${d.terrain_max_m} m · ${d.terrain_edges}/${d.edge_count} cạnh${d.terrain_edges < d.edge_count ? '. Chưa có dữ liệu cao độ cho đoạn này.' : ''}` : 'Chưa có dữ liệu cao độ cho đoạn này.'
          }</strong></div>
          <div class="metric-cell"><label>Hầm chui / đường ngầm</label><strong>${
            d.underpasses && d.underpasses.length ? escapeHtml(d.underpasses.join(', ')) : 'Không đi qua'
          }</strong></div>
          ${m5Html}
        </div>
        ${uncertHtml}
      `;
    }

    return {
      map,
      floodLayer,
      hazardLayer,
      routeLayer,
      ponrLayer,
      renderFloodMap,
      setFloodVisible,
      renderVerifiedHazards,
      renderOriginOnly,
      renderRoutes,
      renderMultimodal,
      renderBreakdownCard,
    };
  }

  function buildRouteList(data, primaryLabel) {
    const list = [{ ...data, label: primaryLabel, blocked: false }];
    const isDup = (cand) =>
      list.some(
        (r) =>
          Math.abs((r.distance_m || 0) - (cand.distance_m || 0)) < 5 &&
          Math.abs((r.total_time_s || 0) - (cand.total_time_s || 0)) < 3 &&
          (r.coords?.length || 0) === (cand.coords?.length || 0)
      );
    if (data.comparison && data.comparison.coords && data.comparison.coords.length >= 2) {
      list.push({
        ...data.comparison,
        label: data.comparison.blocked ? `Ngập ${data.comparison.depth_cm} cm` : 'Tuyến thay thế 1',
        blocked: Boolean(data.comparison.blocked),
        latency_ms: data.latency_ms,
      });
    }
    for (const alt of data.alternatives || []) {
      if (list.length >= 3) break;
      if (alt && alt.coords && alt.coords.length >= 2 && !isDup(alt)) {
        list.push({
          ...alt,
          label: `Tuyến thay thế ${list.length}`,
          blocked: false,
          latency_ms: data.latency_ms,
        });
      }
    }
    return list;
  }

  return { escapeHtml, floodColor, distanceM, bearingDeg, showToast, buildRouteList, createController };
})();
