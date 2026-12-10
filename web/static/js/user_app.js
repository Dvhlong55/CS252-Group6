/* SmartRoute Production User App (Strictly /api/v1/* Real Data & Prod DB) */
(function () {
  const { escapeHtml, showToast, distanceM, buildRouteList, createController } = window.SmartRouteMap;
  const Auth = window.SmartRouteAuth;
  const Geo = window.SmartRouteGeocoder;
  const GpsNav = window.SmartRouteGpsNav;

  const DEFAULT_CENTER = { lat: 10.8045, lon: 106.7145 };
  const GPS_FLOOD_REFRESH_METERS = 1000;
  const FLOOD_CACHE_KEY = 'smartroute_user_flood_cache_v1';
  const FLOOD_CACHE_TTL_MS = 30 * 60 * 1000;

  let mapCtrl = null;
  let navigatorCtrl = null;
  let pickingRole = null;
  let routeList = [];
  let selectedRouteIdx = 0;
  let lastVerifiedFloods = [];
  let floodVisible = true;
  let speechRec = null;
  let userGps = null;
  let gpsWatchId = null;
  let lastFloodGps = null;
  let currentFloodData = null;
  let originIsManual = false;
  let activeAlpha = null;
  let routeReqId = 0;
  let floodReqId = 0;

  const endpoints = {
    origin: null,
    dest: null,
  };

  function setDefaultNowTime() {
    const inp = document.getElementById('userDepartTime');
    if (!inp) return;
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, '0');
    const mm = String(now.getMinutes()).padStart(2, '0');
    inp.value = `${hh}:${mm}`;
  }

  function resolveDepartureDateTime(timeVal) {
    if (!timeVal || !/^\d{2}:\d{2}$/.test(timeVal)) return null;
    const [hh, mm] = timeVal.split(':').map(Number);
    const now = new Date();
    const target = new Date(now.getFullYear(), now.getMonth(), now.getDate(), hh, mm, 0, 0);
    const diffMin = (target.getTime() - now.getTime()) / 60000;
    let isTomorrow = false;
    // Handle midnight-crossing forecast window (e.g., at 23:30 picking 00:15 -> tomorrow)
    let inWindow = diffMin >= -15 && diffMin <= 360;
    if (diffMin < -15 && diffMin + 1440 <= 360) {
      target.setDate(target.getDate() + 1);
      isTomorrow = true;
      inWindow = true;
    }
    const yyyy = target.getFullYear();
    const mo = String(target.getMonth() + 1).padStart(2, '0');
    const dd = String(target.getDate()).padStart(2, '0');
    return { date: `${yyyy}-${mo}-${dd}`, time: timeVal, isTomorrow, inWindow };
  }

  function setPickingRole(role) {
    pickingRole = role;
    const mapEl = document.getElementById('map');
    if (mapEl) mapEl.classList.toggle('picking-point', Boolean(role));
    ['origin', 'dest'].forEach((r) => {
      const btn = document.getElementById(r + 'PinBtn');
      if (btn) btn.setAttribute('aria-pressed', role === r ? 'true' : 'false');
    });
    const hintEl = document.getElementById('pickHint');
    if (hintEl) {
      if (role) {
        hintEl.textContent = `📍 Chạm vào bản đồ để đặt ${role === 'origin' ? 'điểm đi' : 'điểm đến'}. Nhấn Esc để hủy.`;
        hintEl.style.display = 'block';
      } else {
        hintEl.textContent = '';
        hintEl.style.display = 'none';
      }
    }
  }

  function setRouteLoading(isLoading) {
    const btn = document.getElementById('btnFindRoute');
    if (btn) {
      btn.classList.toggle('loading', isLoading);
      btn.textContent = isLoading ? '⏳ Đang tính tuyến...' : 'Tìm Đường Nhanh & An Toàn';
    }
    if (isLoading) {
      const subEl = document.getElementById('etaSub');
      if (subEl) subEl.textContent = '⏳ Đang cập nhật tuyến an toàn & lớp ngập...';
    }
  }

  function isFloodCacheTimeCompatible(cachedDate, cachedTime, curDate, curTime) {
    if (!cachedDate || !curDate || cachedDate !== curDate) return false;
    if (!cachedTime || !curTime) return true;
    const toMin = (t) => {
      const parts = String(t).split(':');
      if (parts.length < 2) return NaN;
      return Number(parts[0]) * 60 + Number(parts[1]);
    };
    const m1 = toMin(cachedTime);
    const m2 = toMin(curTime);
    if (!Number.isFinite(m1) || !Number.isFinite(m2)) return false;
    return Math.abs(m1 - m2) <= 30;
  }

  function readCachedGpsFloodMap(hSafeM, dateStr, timeStr) {
    try {
      const raw = localStorage.getItem(FLOOD_CACHE_KEY);
      if (!raw) return null;
      const cached = JSON.parse(raw);
      if (!cached || !cached.data || cached.data.status !== 'OK') return null;
      if (!Number.isFinite(cached.lat) || !Number.isFinite(cached.lon) || !Number.isFinite(cached.savedAt)) return null;
      if (Date.now() - cached.savedAt >= FLOOD_CACHE_TTL_MS) return null;
      if (Math.abs(Number(cached.hSafeM ?? 0.2) - Number(hSafeM)) >= 0.001) return null;
      if (!isFloodCacheTimeCompatible(cached.dateStr, cached.timeStr, dateStr, timeStr)) return null;
      return cached;
    } catch (_) {
      return null;
    }
  }

  function writeCachedGpsFloodMap(entry) {
    if (!entry || !entry.data || entry.data.status !== 'OK') return;
    try {
      localStorage.setItem(
        FLOOD_CACHE_KEY,
        JSON.stringify({
          lat: Number(entry.lat),
          lon: Number(entry.lon),
          dateStr: entry.dateStr,
          timeStr: entry.timeStr,
          hSafeM: Number(entry.hSafeM),
          savedAt: Date.now(),
          data: entry.data,
        })
      );
    } catch (_) {}
  }

  function renderSafetyAlertBanner(m5Safety) {
    const el = document.getElementById('safetyAlertBanner');
    if (!el) return;
    const lvl = String(m5Safety?.alert_level || 'NONE').toUpperCase();
    const isCrit = lvl === 'CRITICAL' || Boolean(m5Safety?.point_of_no_return);
    const isWarn = lvl === 'WARNING';
    if (!m5Safety || (!isCrit && !isWarn)) {
      el.style.display = 'none';
      el.innerHTML = '';
      return;
    }
    el.style.display = 'block';
    el.style.background = isCrit ? '#dc2626' : '#d97706';
    const title = isCrit
      ? '🚨 CẢNH BÁO KHẨN CẤP · SẮP QUA ĐIỂM QUAY ĐẦU'
      : '⚠️ CẢNH BÁO TIẾP CẬN NGẬP PHÍA TRƯỚC';
    const metrics = [];
    if (m5Safety.min_safety_buffer_s != null) {
      metrics.push(`Đệm an toàn: ${Math.round(m5Safety.min_safety_buffer_s)} giây`);
    }
    if (m5Safety.max_dh_dt_cm_per_min != null && m5Safety.max_dh_dt_cm_per_min > 0) {
      metrics.push(`Nước dâng: ${m5Safety.max_dh_dt_cm_per_min} cm/phút`);
    }
    el.innerHTML = `
      <div style="font-weight:800;margin-bottom:2px">${title}</div>
      <div>${escapeHtml(m5Safety.message_vi || '')}</div>
      ${metrics.length ? `<div style="margin-top:3px;font-size:0.71rem;opacity:0.95">${escapeHtml(metrics.join(' · '))}</div>` : ''}
    `;
  }

  function applyFloodMapResponse(fmap) {
    if (!fmap || !['OK', 'DEGRADED'].includes(fmap.status)) return;
    if (fmap.status === 'OK') {
      currentFloodData = fmap;
      mapCtrl.renderFloodMap(fmap);
    }
    if (fmap.weather_forecast) {
      renderProvenance(fmap.weather_forecast, fmap.status === 'DEGRADED' ? 'DEGRADED_DATA' : null);
    }
    if (Array.isArray(fmap.verified_floods)) {
      lastVerifiedFloods = fmap.verified_floods;
      mapCtrl.renderVerifiedHazards(lastVerifiedFloods);
    }
  }

  // QĐ11: a failed flood-map refresh must never read as "roads are dry".
  // Keep whatever flood layer is already drawn and flag the data as degraded.
  function reportFloodMapFailure(reason) {
    renderProvenance(null);
    const kept = currentFloodData ? 'đang giữ lớp ngập gần nhất' : 'chưa có lớp ngập nào';
    showToast(`⚠️ DEGRADED_DATA: ${reason} — ${kept}; không coi đường là khô.`);
  }

  function enterFloodOnlyMode({ pan = false } = {}) {
    routeList = [];
    renderSafetyAlertBanner(null);
    const breakdownEl = document.getElementById('routeBreakdownCard');
    if (breakdownEl) breakdownEl.style.display = 'none';
    const etaEl = document.getElementById('etaValue');
    const subEl = document.getElementById('etaSub');
    if (etaEl) {
      etaEl.textContent = 'Bản đồ ngập 5 km';
      etaEl.style.color = '#1d4ed8';
    }
    if (subEl) {
      subEl.textContent = 'Để trống điểm đến để chỉ xem ngập · Nhập điểm đến để tìm đường';
    }
    const navBtn = document.getElementById('btnStartGpsNav');
    if (navBtn) navBtn.disabled = true;
    if (endpoints.origin && Number.isFinite(endpoints.origin.lat) && Number.isFinite(endpoints.origin.lon)) {
      mapCtrl.renderOriginOnly(endpoints.origin.lat, endpoints.origin.lon, { pan });
    } else if (mapCtrl) {
      mapCtrl.routeLayer.clearLayers();
    }
  }

  async function fetchAndRenderFloodMap({ lat, lon, saveGpsCache = false } = {}) {
    const reqId = ++floodReqId;
    const veh = Auth.state.activeVehicle;
    const targetLat = Number.isFinite(lat) ? lat : DEFAULT_CENTER.lat;
    const targetLon = Number.isFinite(lon) ? lon : DEFAULT_CENTER.lon;
    const floodParams = new URLSearchParams({
      lat: String(targetLat),
      lon: String(targetLon),
      veh: veh.display_name,
      custom_h: String(veh.h_safe_m),
      radius_m: '5000',
    });
    const timeVal = document.getElementById('userDepartTime')?.value;
    const dep = resolveDepartureDateTime(timeVal);
    if (dep) {
      floodParams.set('date', dep.date);
      floodParams.set('time', dep.time);
    }
    try {
      const resp = await fetch('/api/v1/flood-map?' + floodParams.toString(), { credentials: 'include' });
      if (reqId !== floodReqId) return null;
      if (!resp.ok) {
        reportFloodMapFailure(`máy chủ trả về HTTP ${resp.status}`);
        return null;
      }
      const fmap = await resp.json();
      if (reqId !== floodReqId) return null;
      if (!fmap || !['OK', 'DEGRADED'].includes(fmap.status)) {
        reportFloodMapFailure('không tải được bản đồ ngập');
      } else {
        applyFloodMapResponse(fmap);
        if (fmap.status === 'OK' && saveGpsCache && !originIsManual && dep) {
          writeCachedGpsFloodMap({
            lat: targetLat,
            lon: targetLon,
            dateStr: dep.date,
            timeStr: dep.time,
            hSafeM: veh.h_safe_m,
            data: fmap,
          });
        }
      }
      return fmap;
    } catch (_) {
      if (reqId === floodReqId) reportFloodMapFailure('không kết nối được máy chủ bản đồ ngập');
      return null;
    }
  }

  async function resolveTypedEndpoint(role) {
    const inputEl = document.getElementById(role + 'Input');
    const text = (inputEl?.value || '').trim();
    if (!text) return null;
    const cur = endpoints[role];
    if (cur && cur.label === text) return cur;
    const coords = Geo.parseCoords(text);
    if (coords) {
      const picked = {
        key: 'map',
        label: `${coords.lat.toFixed(5)}, ${coords.lon.toFixed(5)}`,
        lat: coords.lat,
        lon: coords.lon,
      };
      if (inputEl) inputEl.value = picked.label;
      return picked;
    }
    try {
      const resp = await fetch(`/api/v1/geocode?q=${encodeURIComponent(text)}&limit=1`, { credentials: 'include' });
      if (resp.ok) {
        const data = await resp.json();
        const top = (data.candidates || [])[0];
        if (top) {
          const picked = {
            key: 'map',
            label: top.matched_address,
            lat: top.latitude,
            lon: top.longitude,
          };
          if (inputEl) inputEl.value = picked.label;
          Geo.saveRecent(picked);
          return picked;
        }
      }
    } catch (_) {}
    return false;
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

  function renderProvenance(weather, routeStatus = null, reasonCodes = null) {
    const el = document.getElementById('provenanceCard');
    if (!el) return;
    if (!weather) {
      el.className = 'provenance-card stale';
      el.innerHTML = '<strong>⚠️ DEGRADED_DATA · Không kết nối được máy chủ dữ liệu thời tiết thực</strong>';
      return;
    }
    const fresh = weather.freshness || 'UNAVAILABLE';
    const rain = weather.rainfall_1h_mm != null ? `${weather.rainfall_1h_mm} mm/1h` : 'N/A';
    const tide = weather.tide_level_m != null ? `${Number(weather.tide_level_m).toFixed(2)} m` : 'N/A';
    const drain = weather.effective_drainage_mm_h != null ? `${weather.effective_drainage_mm_h} mm/h` : 'N/A';
    const isDegraded = routeStatus === 'DEGRADED_DATA' || (fresh !== 'LIVE' && fresh !== 'CACHED');

    if (!isDegraded) {
      el.className = 'provenance-card live';
      el.innerHTML = `
        <div><strong>🌦️ Dữ liệu thực (${escapeHtml(fresh)})</strong> · Nguồn: ${escapeHtml(weather.provider || 'Open-Meteo')} + UTide/Phú An</div>
        <div>Mưa: <strong>${rain}</strong> · Triều: <strong>${tide}</strong> · C_drain: <strong>${drain}</strong></div>
      `;
    } else {
      const codes = Array.isArray(reasonCodes) && reasonCodes.length ? ` · ${escapeHtml(reasonCodes.join(', '))}` : '';
      el.className = 'provenance-card stale';
      el.innerHTML = `
        <div><strong>⚠️ DEGRADED_DATA (${escapeHtml(fresh)}) — Giữ mức ngập gần nhất, không coi đường là khô${codes}</strong></div>
        <div>Triều thiên văn: <strong>${tide}</strong> · Mưa gần nhất: <strong>${rain}</strong>${
          weather.fallback_reason ? ` · Lý do: ${escapeHtml(weather.fallback_reason)}` : ''
        }</div>
      `;
    }
  }

  function selectRoute(idx) {
    if (!routeList[idx]) return;
    selectedRouteIdx = idx;
    const r = routeList[idx];
    mapCtrl.renderRoutes(routeList, selectedRouteIdx, selectRoute);
    mapCtrl.renderBreakdownCard(document.getElementById('routeBreakdownCard'), r);

    const etaEl = document.getElementById('etaValue');
    const subEl = document.getElementById('etaSub');
    if (etaEl) {
      etaEl.textContent = `${r.eta_minutes} phút`;
      etaEl.style.color = r.blocked ? '#dc2626' : r.flood_coverage?.message_vi ? '#92400e' : '#059669';
    }
    if (subEl) {
      const km = (r.distance_m / 1000).toFixed(2);
      subEl.textContent = `${km} km · ${r.blocked ? 'Tuyến so sánh bị ngập (không nên đi)' : r.label}`;
    }
    const navBtn = document.getElementById('btnStartGpsNav');
    if (navBtn) navBtn.disabled = Boolean(r.blocked);
  }

  async function runRouting(opts = {}) {
    const { skipFloodMap = false, fromFindButton = false } = opts || {};
    const reqId = ++routeReqId;

    if (fromFindButton) {
      const origTxt = (document.getElementById('originInput')?.value || '').trim();
      const destTxt = (document.getElementById('destInput')?.value || '').trim();
      if (!origTxt) {
        if (userGps) {
          originIsManual = false;
          endpoints.origin = { key: 'map', label: 'Vị trí hiện tại (GPS)', lat: userGps.lat, lon: userGps.lon, isGps: true };
          const oInp = document.getElementById('originInput');
          if (oInp) oInp.value = endpoints.origin.label;
        } else if (destTxt) {
          showToast('⚠️ Vui lòng nhập điểm đi hoặc bật GPS.');
          return;
        }
      } else {
        const resolvedOrig = await resolveTypedEndpoint('origin');
        if (resolvedOrig === false) {
          showToast(`⚠️ Không tìm thấy điểm đi "${origTxt}".`);
          return;
        }
        if (resolvedOrig !== endpoints.origin) {
          originIsManual = !resolvedOrig.isGps;
          endpoints.origin = resolvedOrig;
        }
      }

      if (!destTxt) {
        endpoints.dest = null;
      } else {
        const resolvedDest = await resolveTypedEndpoint('dest');
        if (resolvedDest === false) {
          showToast(`⚠️ Không tìm thấy điểm đến "${destTxt}".`);
          return;
        }
        endpoints.dest = resolvedDest;
      }
    }

    const effOrigin =
      endpoints.origin ||
      (userGps
        ? { key: 'map', label: 'Vị trí hiện tại (GPS)', lat: userGps.lat, lon: userGps.lon, isGps: true }
        : { key: 'map', label: 'Bình Thạnh', lat: DEFAULT_CENTER.lat, lon: DEFAULT_CENTER.lon });

    if (!endpoints.dest) {
      enterFloodOnlyMode({ pan: originIsManual || fromFindButton });
      if (!skipFloodMap) {
        await fetchAndRenderFloodMap({
          lat: effOrigin.lat,
          lon: effOrigin.lon,
          saveGpsCache: !originIsManual && Boolean(userGps),
        });
      }
      return;
    }

    if (!endpoints.origin) endpoints.origin = effOrigin;

    setRouteLoading(true);

    const veh = Auth.state.activeVehicle;
    const params = new URLSearchParams({
      veh: veh.display_name,
      tier: veh.tier,
      custom_h: String(veh.h_safe_m),
      alternatives: 'true',
    });
    if (activeAlpha != null) params.set('alpha', String(activeAlpha));
    buildEndpointParams(params);

    const floodParams = new URLSearchParams({
      lat: String(endpoints.origin.lat),
      lon: String(endpoints.origin.lon),
      veh: veh.display_name,
      custom_h: String(veh.h_safe_m),
      radius_m: '5000',
    });

    const timeVal = document.getElementById('userDepartTime')?.value;
    const dep = resolveDepartureDateTime(timeVal);
    if (dep) {
      params.set('date', dep.date);
      params.set('time', dep.time);
      floodParams.set('date', dep.date);
      floodParams.set('time', dep.time);
    }

    try {
      const [routeResp, mapResp] = await Promise.all([
        fetch('/api/v1/route?' + params.toString(), { credentials: 'include' }),
        skipFloodMap
          ? Promise.resolve(null)
          : fetch('/api/v1/flood-map?' + floodParams.toString(), { credentials: 'include' }),
      ]);
      if (reqId !== routeReqId) return;

      const data = await routeResp.json();
      if (reqId !== routeReqId) return;

      if (!routeResp.ok || data.status === 'INVALID_INPUT' || data.status === 'NO_SAFE_ROUTE') {
        renderProvenance(data.weather_forecast, data.status, data.reason_codes);
        renderSafetyAlertBanner(null);
        routeList = [];
        document.getElementById('routeBreakdownCard').style.display = 'none';
        const mm = data.multimodal;
        if (data.status === 'NO_SAFE_ROUTE' && mm && mm.mode === 'multimodal' && Array.isArray(mm.legs) && mm.legs.length >= 2) {
          mapCtrl.renderMultimodal(mm);
          const totalMin = Math.max(1, Math.round((mm.total_time_s || 0) / 60));
          const transferMin = Math.round((mm.hub?.transfer_s || 600) / 60);
          document.getElementById('etaValue').textContent = `~${totalMin} phút (2 chặng)`;
          document.getElementById('etaValue').style.color = '#7c3aed';
          document.getElementById('etaSub').textContent = `Đổi xe qua ${mm.hub?.name || 'điểm trung chuyển'} (chuyển ${transferMin}p)`;
        } else {
          mapCtrl.routeLayer.clearLayers();
          document.getElementById('etaValue').textContent = data.status === 'NO_SAFE_ROUTE' ? 'Không có đường an toàn' : 'Lỗi đầu vào';
          document.getElementById('etaValue').style.color = '#dc2626';
          document.getElementById('etaSub').textContent = data.explanation || data.detail || 'Vui lòng chọn điểm trong Bình Thạnh hoặc giờ hiện tại..+6h.';
        }
        const navBtn = document.getElementById('btnStartGpsNav');
        if (navBtn) navBtn.disabled = true;
        if (mapResp && mapResp.ok) {
          const fmap = await mapResp.json();
          if (reqId === routeReqId && ['OK', 'DEGRADED'].includes(fmap.status)) {
            applyFloodMapResponse(fmap);
          }
        }
        return;
      }

      renderProvenance(data.weather_forecast, data.status, data.reason_codes);
      renderSafetyAlertBanner(data.m5_safety);
      lastVerifiedFloods = data.verified_floods || [];
      mapCtrl.renderVerifiedHazards(lastVerifiedFloods);

      const primaryLabel = data.flood_coverage?.message_vi
        ? 'Thời gian ước tính'
        : data.is_rerouted
          ? 'An toàn (đã né ngập)'
          : 'Nhanh & An toàn';
      routeList = buildRouteList(data, primaryLabel);
      selectRoute(0);
      if (navigatorCtrl.isRunning()) {
        navigatorCtrl.updateActiveRoute(routeList[0], lastVerifiedFloods);
      }

      if (mapResp && mapResp.ok) {
        const fmap = await mapResp.json();
        if (reqId !== routeReqId) return;
        if (['OK', 'DEGRADED'].includes(fmap.status)) {
          applyFloodMapResponse(fmap);
          if (fmap.status === 'OK' && !originIsManual && userGps && dep) {
            writeCachedGpsFloodMap({
              lat: endpoints.origin.lat,
              lon: endpoints.origin.lon,
              dateStr: dep.date,
              timeStr: dep.time,
              hSafeM: veh.h_safe_m,
              data: fmap,
            });
          }
        }
      }
    } catch (err) {
      if (reqId !== routeReqId) return;
      renderProvenance(null);
      showToast('⚠️ Mất kết nối máy chủ. Đang thử tải đồ thị offline...');
      try {
        await fetch('/api/v1/offline-graph');
      } catch (_) {}
    } finally {
      if (reqId === routeReqId) setRouteLoading(false);
    }
  }

  async function runAiQuery() {
    const inp = document.getElementById('aiQueryInput');
    const text = (inp?.value || '').trim();
    if (!text) return;
    const resp = await fetch('/api/v1/parse-query', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    });
    const data = await resp.json();
    if (!resp.ok || !data.parsed) {
      showToast('⚠️ Không trích xuất được câu lệnh.');
      return;
    }
    if (data.guardrails && data.guardrails.guardrails_passed === false) {
      const warn = (data.guardrails.warnings || []).join('; ') || 'Câu lệnh chưa đủ tin cậy hoặc có tham số không hợp lệ.';
      showToast(`⚠️ Guardrails: ${warn}`, 4500);
      return;
    }
    originIsManual = true;
    endpoints.origin = {
      key: data.origin_key,
      label: data.origin_label,
      lat: data.origin_coords[0],
      lon: data.origin_coords[1],
    };
    endpoints.dest = {
      key: data.dest_key,
      label: data.dest_label,
      lat: data.dest_coords[0],
      lon: data.dest_coords[1],
    };
    document.getElementById('originInput').value = endpoints.origin.label;
    document.getElementById('destInput').value = endpoints.dest.label;
    activeAlpha = data.alpha ?? data.alpha_mode ?? null;
    let timeNote = '';
    if (data.departure_time) {
      const parsedDep = resolveDepartureDateTime(data.departure_time);
      if (parsedDep && parsedDep.inWindow) {
        document.getElementById('userDepartTime').value = data.departure_time;
      } else {
        setDefaultNowTime();
        timeNote = ` · dùng giờ hiện tại (${data.departure_time} ngoài khung +6h)`;
      }
    }
    const foundVeh = Auth.state.vehicles.find(
      (v) => v.display_name.toLowerCase() === String(data.vehicle_name || '').toLowerCase()
    );
    if (foundVeh) await Auth.selectVehicleById(foundVeh.id, { silent: true, skipOnChange: true });
    const modeNote = data.alpha_mode ? ` · ${data.alpha_mode}` : '';
    showToast(`✨ ${data.origin_label} → ${data.dest_label} (${data.vehicle_name}${modeNote}${timeNote})`);
    await runRouting();
  }

  async function openDepartureAdvisor() {
    if (!endpoints.dest) {
      showToast('⚠️ Vui lòng nhập điểm đến trước khi xem giờ khởi hành vàng.');
      return;
    }
    if (!endpoints.origin) {
      endpoints.origin = userGps
        ? { key: 'map', label: 'Vị trí hiện tại (GPS)', lat: userGps.lat, lon: userGps.lon, isGps: true }
        : { key: 'map', label: 'Bình Thạnh', lat: DEFAULT_CENTER.lat, lon: DEFAULT_CENTER.lon };
    }
    const modal = document.getElementById('advisorModal');
    const body = document.getElementById('advisorBody');
    modal.style.display = 'flex';
    body.innerHTML = '<div style="font-size:0.8rem;color:#64748b">Đang tính cửa sổ khởi hành thực tế (0..+2 giờ)...</div>';

    const veh = Auth.state.activeVehicle;
    const params = new URLSearchParams({ veh: veh.display_name, tier: veh.tier, custom_h: String(veh.h_safe_m) });
    buildEndpointParams(params);
    const resp = await fetch('/api/v1/departure-advisor?' + params.toString(), { credentials: 'include' });
    const data = await resp.json();
    if (!resp.ok || !data.slots) {
      body.innerHTML = `<div style="color:#dc2626">${escapeHtml(data.error || 'Không tính được khuyến nghị.')}</div>`;
      return;
    }
    body.innerHTML =
      `<div style="font-size:0.8rem;font-weight:700;color:#059669;margin-bottom:6px">⭐ ${escapeHtml(data.recommendation)}</div>` +
      data.slots
        .map(
          (s) => `<button type="button" class="dropdown-item" data-slot-time="${escapeHtml(s.time)}" style="border:1px solid ${
            s.is_golden && !s.flood_coverage?.message_vi ? '#86efac' : '#e2e8f0'
          };background:#f8fafc;margin-bottom:5px;flex-direction:row;justify-content:space-between">
            <span><strong>${escapeHtml(s.time)}</strong> ${s.is_golden && !s.flood_coverage?.message_vi ? 'GIỜ VÀNG' : ''}</span>
            <span>ETA <strong>${s.eta_minutes == null ? '—' : s.eta_minutes + 'p'}</strong> · ${s.flood_coverage?.message_vi ? escapeHtml(s.flood_coverage.message_vi) : `Ngập ${s.max_flood_cm} cm`}</span>
          </button>`
        )
        .join('');
    body.querySelectorAll('[data-slot-time]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.getElementById('userDepartTime').value = btn.getAttribute('data-slot-time');
        modal.style.display = 'none';
        runRouting();
      });
    });
  }

  async function openRealNewsModal() {
    const modal = document.getElementById('newsModal');
    const body = document.getElementById('newsBody');
    modal.style.display = 'flex';
    body.innerHTML = '<div style="font-size:0.8rem;color:#64748b">Đang tải bản tin ngập thật từ cơ sở dữ liệu...</div>';
    const resp = await fetch('/api/v1/news', { credentials: 'include' });
    const data = await resp.json();
    if (!data.articles || !data.articles.length) {
      body.innerHTML =
        '<div style="padding:12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;font-size:0.8rem;color:#475569">Hiện chưa có bản tin ngập mới tại Bình Thạnh từ nguồn báo chí chính thống (VnExpress, Tuổi Trẻ, Thanh Niên). Hệ thống quét tự động mỗi 10 phút.</div>';
      return;
    }
    body.innerHTML = data.articles
      .map(
        (a) => `<div style="border:1px solid #e2e8f0;border-radius:9px;padding:9px;font-size:0.78rem">
          <div style="display:flex;justify-content:space-between;color:#64748b;font-size:0.7rem">
            <strong style="color:#ea580c">${escapeHtml(a.source_name)}</strong>
            <span>${escapeHtml(a.published_at || '')}</span>
          </div>
          <div style="font-weight:700;margin:4px 0">${escapeHtml(a.title)}</div>
          <div style="color:#475569">${escapeHtml(a.parsed_street || '')} · Ngập ~${Math.round((a.parsed_depth_m || 0) * 100)} cm</div>
        </div>`
      )
      .join('');
  }

  async function submitHazard() {
    const text = (document.getElementById('hazardTextInput')?.value || '').trim();
    const resBox = document.getElementById('hazardFeedbackBox');
    if (!text) return;
    const payload = { text };
    if (userGps) {
      payload.lat = userGps.lat;
      payload.lon = userGps.lon;
    }
    const resp = await fetch('/api/v1/hazards', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    resBox.style.display = 'block';
    if (!resp.ok || data.ignored) {
      resBox.style.background = '#fef2f2';
      resBox.style.color = '#991b1b';
      resBox.textContent = '⚠️ ' + (data.reason || data.detail || 'Không nhận diện được sự cố.');
      return;
    }
    resBox.style.background = data.verified ? '#f0fdf4' : '#fffbeb';
    resBox.style.color = data.verified ? '#166534' : '#92400e';
    const anomalyNote =
      data.anomaly_flag === 'DRY_WEATHER_ANOMALY'
        ? ' (Phát hiện bất thường trời khô → yêu cầu 3 người xác thực độc lập)'
        : '';
    resBox.textContent = data.verified
      ? `✅ Đã xác thực đồng thuận (${Math.round(data.consensus_probability * 100)}%) tại ${data.parsed.street} (${data.parsed.depth_cm} cm)!`
      : `⏳ Đã ghi nhận tạm (${Math.round((data.consensus_probability || 0) * 100)}% < 80% — chưa chặn đường) tại ${data.parsed.street} (${data.parsed.depth_cm} cm). Cần ${data.required_quorum} thiết bị độc lập xác thực${anomalyNote}.`;
    await runRouting();
  }

  function openPostTripFeedback(finishedRoute) {
    const modal = document.getElementById('feedbackModal');
    if (!modal) return;
    const coords = finishedRoute.coords || [];
    const fallbackOrig = coords[0] || [DEFAULT_CENTER.lat, DEFAULT_CENTER.lon];
    const fallbackDest = coords[coords.length - 1] || fallbackOrig;
    modal.dataset.routeJson = JSON.stringify({
      origin_lat: endpoints.origin?.lat ?? fallbackOrig[0],
      origin_lon: endpoints.origin?.lon ?? fallbackOrig[1],
      dest_lat: endpoints.dest?.lat ?? fallbackDest[0],
      dest_lon: endpoints.dest?.lon ?? fallbackDest[1],
      vehicle_tier: Auth.state.activeVehicle.tier,
      h_safe_m: Auth.state.activeVehicle.h_safe_m,
      predicted_max_depth_m: finishedRoute.max_depth_m || 0,
      edge_ids: (finishedRoute.edges || []).slice(0, 60),
    });
    modal.style.display = 'flex';
  }

  async function submitPostTripFeedback(condition) {
    const modal = document.getElementById('feedbackModal');
    const base = JSON.parse(modal.dataset.routeJson || '{}');
    const depthRaw = document.getElementById('fbDepthInput')?.value;
    const comment = document.getElementById('fbCommentInput')?.value || '';
    const resp = await fetch('/api/v1/feedback', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...base,
        actual_condition: condition,
        actual_depth_cm: depthRaw ? Number(depthRaw) : null,
        comment,
      }),
    });
    if (resp.ok) {
      showToast('🙏 Cảm ơn bạn! Dữ liệu thực tế đã được lưu để hiệu chỉnh mô hình.');
    }
    modal.style.display = 'none';
  }

  function initVoiceInput() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return;
    speechRec = new SR();
    speechRec.lang = 'vi-VN';
    speechRec.onresult = (ev) => {
      const txt = ev.results[0][0].transcript;
      document.getElementById('hazardTextInput').value = txt;
    };
  }

  function stopIdleGpsTracking() {
    if (gpsWatchId !== null && navigator.geolocation) {
      navigator.geolocation.clearWatch(gpsWatchId);
      gpsWatchId = null;
    }
  }

  function startIdleGpsTracking() {
    const veh = Auth.state.activeVehicle;
    const timeVal = document.getElementById('userDepartTime')?.value;
    const dep = resolveDepartureDateTime(timeVal);
    if (dep) {
      const cached = readCachedGpsFloodMap(veh.h_safe_m, dep.date, dep.time);
      if (cached) {
        lastFloodGps = { lat: cached.lat, lon: cached.lon };
        // Label replayed data honestly: it is a local cache (<= 30 min), not a live fetch.
        const wf = cached.data.weather_forecast;
        if (wf && String(wf.freshness || '').toUpperCase() === 'LIVE') {
          cached.data.weather_forecast = { ...wf, freshness: 'CACHED' };
        }
        applyFloodMapResponse(cached.data);
      }
    }

    if (!navigator.geolocation) {
      if (!currentFloodData) {
        fetchAndRenderFloodMap({ lat: DEFAULT_CENTER.lat, lon: DEFAULT_CENTER.lon });
      }
      return;
    }
    if (gpsWatchId !== null) return;

    gpsWatchId = navigator.geolocation.watchPosition(
      (pos) => {
        const lat = pos.coords.latitude;
        const lon = pos.coords.longitude;
        userGps = { lat, lon };
        if (navigatorCtrl && navigatorCtrl.isRunning()) return;
        if (originIsManual) return;

        endpoints.origin = { key: 'map', label: 'Vị trí hiện tại (GPS)', lat, lon, isGps: true };
        const originInp = document.getElementById('originInput');
        if (originInp && document.activeElement !== originInp) {
          originInp.value = endpoints.origin.label;
        }
        if (!endpoints.dest) {
          enterFloodOnlyMode({ pan: !lastFloodGps });
        }

        const distMoved = lastFloodGps ? distanceM(lastFloodGps.lat, lastFloodGps.lon, lat, lon) : Infinity;
        if (currentFloodData && lastFloodGps && distMoved <= GPS_FLOOD_REFRESH_METERS) {
          return;
        }
        lastFloodGps = { lat, lon };
        if (endpoints.dest) {
          runRouting();
        } else {
          fetchAndRenderFloodMap({ lat, lon, saveGpsCache: true });
        }
      },
      () => {
        if (!originIsManual && !currentFloodData) {
          fetchAndRenderFloodMap({ lat: DEFAULT_CENTER.lat, lon: DEFAULT_CENTER.lon });
          showToast('⚠️ Không lấy được GPS, đang hiển thị bản đồ ngập Bình Thạnh.');
        }
      },
      { enableHighAccuracy: true, maximumAge: 30000, timeout: 10000 }
    );
  }

  function bindEvents() {
    document.getElementById('btnTogglePanel').addEventListener('click', () => {
      document.getElementById('sidebarPanel').classList.toggle('collapsed');
    });
    document.getElementById('btnFindRoute').addEventListener('click', () => runRouting({ fromFindButton: true }));
    ['originInput', 'destInput'].forEach((id) => {
      const inp = document.getElementById(id);
      if (!inp) return;
      inp.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          const drop = document.getElementById(id === 'originInput' ? 'originDropdown' : 'destDropdown');
          if (!drop || drop.style.display === 'none') {
            e.preventDefault();
            runRouting({ fromFindButton: true });
          }
        }
      });
    });
    document.getElementById('btnClearOrigin')?.addEventListener('click', () => {
      originIsManual = false;
      const originInp = document.getElementById('originInput');
      if (originInp) {
        originInp.value = '';
        originInp.focus();
      }
      endpoints.origin = userGps
        ? { key: 'map', label: 'Vị trí hiện tại (GPS)', lat: userGps.lat, lon: userGps.lon, isGps: true }
        : null;
      if (!endpoints.dest) enterFloodOnlyMode();
    });
    document.getElementById('btnClearDest')?.addEventListener('click', () => {
      endpoints.dest = null;
      const destInp = document.getElementById('destInput');
      if (destInp) {
        destInp.value = '';
        destInp.focus();
      }
      enterFloodOnlyMode();
    });
    document.getElementById('btnAiParse').addEventListener('click', runAiQuery);
    document.getElementById('aiQueryInput').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') runAiQuery();
    });
    document.getElementById('btnNowTime').addEventListener('click', () => {
      setDefaultNowTime();
      runRouting();
    });
    document.getElementById('userDepartTime').addEventListener('change', () => runRouting());
    document.getElementById('btnToggleFloodLayer').addEventListener('click', (e) => {
      floodVisible = !floodVisible;
      e.currentTarget.classList.toggle('active', floodVisible);
      mapCtrl.setFloodVisible(floodVisible);
    });
    document.getElementById('btnAdvisor').addEventListener('click', openDepartureAdvisor);
    document.getElementById('btnRealNews').addEventListener('click', openRealNewsModal);

    // Swap origin <-> destination
    document.getElementById('btnSwapEndpoints')?.addEventListener('click', () => {
      if (!endpoints.origin || !endpoints.dest) {
        showToast('⚠️ Cần có cả điểm đi và điểm đến để đảo chiều.');
        return;
      }
      originIsManual = true;
      const prevOrigin = endpoints.origin;
      endpoints.origin = endpoints.dest;
      endpoints.dest = prevOrigin;
      document.getElementById('originInput').value = endpoints.origin.label;
      document.getElementById('destInput').value = endpoints.dest.label;
      if (pickingRole) setPickingRole(null);
      showToast('⇅ Đã đảo chiều điểm đi ↔ điểm đến');
      runRouting();
    });

    // Pin on map
    ['origin', 'dest'].forEach((role) => {
      document.getElementById(role + 'PinBtn').addEventListener('click', () => {
        const nextRole = pickingRole === role ? null : role;
        setPickingRole(nextRole);
        showToast(nextRole ? `Chạm vào bản đồ để đặt ${role === 'origin' ? 'điểm đi' : 'điểm đến'}` : 'Đã hủy chọn điểm');
      });
    });

    // Escape cancels map picking or closes open modal
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape') return;
      if (pickingRole) {
        setPickingRole(null);
        showToast('Đã hủy chọn điểm trên bản đồ');
        return;
      }
      document.querySelectorAll('.modal-backdrop').forEach((m) => {
        if (m.style.display === 'flex') m.style.display = 'none';
      });
    });

    document.getElementById('btnUseMyGpsOrigin').addEventListener('click', () => {
      if (!navigator.geolocation) return showToast('⚠️ Trình duyệt không hỗ trợ GPS.');
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          originIsManual = false;
          userGps = { lat: pos.coords.latitude, lon: pos.coords.longitude };
          lastFloodGps = { lat: userGps.lat, lon: userGps.lon };
          endpoints.origin = { key: 'map', label: 'Vị trí hiện tại (GPS)', lat: userGps.lat, lon: userGps.lon, isGps: true };
          document.getElementById('originInput').value = endpoints.origin.label;
          runRouting();
        },
        () => showToast('⚠️ Không lấy được GPS hiện tại.')
      );
    });

    // Live GPS Navigation button
    document.getElementById('btnStartGpsNav').addEventListener('click', () => {
      if (navigatorCtrl.isRunning()) {
        navigatorCtrl.stop(true);
      } else {
        navigatorCtrl.start(routeList[selectedRouteIdx], lastVerifiedFloods);
      }
    });

    // Account & Vehicle Modal
    const accModal = document.getElementById('accountModal');
    const openAcc = () => {
      Auth.renderVehicleList('');
      document.getElementById('authLoggedOutBox').style.display = Auth.state.authenticated ? 'none' : 'flex';
      document.getElementById('authLoggedInBox').style.display = Auth.state.authenticated ? 'flex' : 'none';
      if (Auth.state.user) {
        document.getElementById('loggedInUserName').textContent = `${Auth.state.user.username} (${Auth.state.user.role})`;
      }
      accModal.style.display = 'flex';
    };
    document.getElementById('btnAccount').addEventListener('click', openAcc);
    document.getElementById('vehicleBar').addEventListener('click', openAcc);
    document.getElementById('vehicleSearchInput').addEventListener('input', (e) => Auth.renderVehicleList(e.target.value));
    document.getElementById('btnAddCustomVeh').addEventListener('click', () => {
      const m = document.getElementById('customVehModel').value.trim();
      const t = document.getElementById('customVehTier').value;
      const tierDefaults = { SCOOTER_AUTO: 20, MOTORBIKE_MANUAL: 30, SEDAN: 25, SUV: 50 };
      if (m) Auth.addCustomVehicle(m, t, tierDefaults[t] || 20);
    });
    document.getElementById('btnDoLogin').addEventListener('click', async () => {
      try {
        await Auth.login(document.getElementById('authUser').value, document.getElementById('authPass').value);
        openAcc();
      } catch (e) {
        showToast('⚠️ ' + e.message);
      }
    });
    document.getElementById('authPass').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') document.getElementById('btnDoLogin').click();
    });
    document.getElementById('btnDoRegister').addEventListener('click', async () => {
      try {
        await Auth.register(document.getElementById('authUser').value, document.getElementById('authPass').value);
        openAcc();
      } catch (e) {
        showToast('⚠️ ' + e.message);
      }
    });
    document.getElementById('btnDoLogout').addEventListener('click', async () => {
      await Auth.logout();
      openAcc();
    });

    // Hazard modal
    document.getElementById('fabReport').addEventListener('click', () => {
      document.getElementById('hazardFeedbackBox').style.display = 'none';
      document.getElementById('hazardModal').style.display = 'flex';
    });
    document.getElementById('btnVoiceHazard').addEventListener('click', () => {
      if (!speechRec) return showToast('⚠️ Trình duyệt không hỗ trợ nhận diện giọng nói.');
      speechRec.start();
      showToast('🎤 Đang nghe... Hãy nói tên đường và mức ngập');
    });
    document.getElementById('btnHazardGps').addEventListener('click', () => {
      if (!navigator.geolocation) return;
      navigator.geolocation.getCurrentPosition((p) => {
        userGps = { lat: p.coords.latitude, lon: p.coords.longitude };
        showToast('📍 Đã đính kèm tọa độ GPS hiện tại');
      });
    });
    document.getElementById('btnSubmitHazard').addEventListener('click', submitHazard);
    document.querySelectorAll('[data-hazard-preset]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.getElementById('hazardTextInput').value = btn.getAttribute('data-hazard-preset');
      });
    });

    // Feedback modal buttons
    document.querySelectorAll('[data-fb-cond]').forEach((btn) => {
      btn.addEventListener('click', () => submitPostTripFeedback(btn.getAttribute('data-fb-cond')));
    });

    // Close modals (button or clicking dark backdrop)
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
  }

  window.addEventListener('pagehide', stopIdleGpsTracking);
  window.addEventListener('pageshow', (event) => {
    if (event.persisted) startIdleGpsTracking();
  });

  window.addEventListener('DOMContentLoaded', async () => {
    mapCtrl = createController('map');
    mapCtrl.map.on('click', (e) => {
      if (!pickingRole) return;
      const role = pickingRole;
      setPickingRole(null);
      if (role === 'origin') originIsManual = true;
      endpoints[role] = {
        key: 'map',
        label: `${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)}`,
        lat: e.latlng.lat,
        lon: e.latlng.lng,
      };
      document.getElementById(role + 'Input').value = endpoints[role].label;
      runRouting();
    });

    navigatorCtrl = GpsNav.createNavigator({
      map: mapCtrl.map,
      onOffRouteReroute: (lat, lon) => {
        endpoints.origin = { key: 'map', label: 'Vị trí GPS', lat, lon };
        document.getElementById('originInput').value = endpoints.origin.label;
        runRouting({ skipFloodMap: true });
      },
      onFinish: openPostTripFeedback,
    });

    Geo.attachAutocomplete({
      inputEl: document.getElementById('originInput'),
      dropdownEl: document.getElementById('originDropdown'),
      getSavedPlaces: () => Auth.state.savedPlaces,
      onSelect: (p) => {
        originIsManual = true;
        endpoints.origin = { key: p.key || 'map', label: p.label, lat: p.lat, lon: p.lon };
        runRouting();
      },
    });
    Geo.attachAutocomplete({
      inputEl: document.getElementById('destInput'),
      dropdownEl: document.getElementById('destDropdown'),
      getSavedPlaces: () => Auth.state.savedPlaces,
      onSelect: (p) => {
        endpoints.dest = { key: p.key || 'map', label: p.label, lat: p.lat, lon: p.lon };
        runRouting();
      },
    });

    setDefaultNowTime();
    initVoiceInput();
    bindEvents();
    await Auth.init(() => runRouting());
    enterFloodOnlyMode();
    startIdleGpsTracking();

    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/static/sw.js').catch(() => {});
    }
  });
})();
