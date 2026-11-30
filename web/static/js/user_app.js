/* SmartRoute Production User App (Strictly /api/v1/* Real Data & Prod DB) */
(function () {
  const { escapeHtml, showToast, createController } = window.SmartRouteMap;
  const Auth = window.SmartRouteAuth;
  const Geo = window.SmartRouteGeocoder;
  const GpsNav = window.SmartRouteGpsNav;

  let mapCtrl = null;
  let navigatorCtrl = null;
  let pickingRole = null;
  let routeList = [];
  let selectedRouteIdx = 0;
  let lastVerifiedFloods = [];
  let floodVisible = true;
  let speechRec = null;
  let userGps = null;
  let routeReqId = 0;

  const endpoints = {
    origin: { key: 'hang_xanh', label: 'Ngã tư Hàng Xanh', lat: 10.8016, lon: 106.7115 },
    dest: { key: 'ftu2', label: 'ĐH Ngoại Thương CS2', lat: 10.8048, lon: 106.7176 },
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
    if (diffMin < -15 && diffMin + 1440 <= 360) {
      target.setDate(target.getDate() + 1);
      isTomorrow = true;
    }
    const yyyy = target.getFullYear();
    const mo = String(target.getMonth() + 1).padStart(2, '0');
    const dd = String(target.getDate()).padStart(2, '0');
    return { date: `${yyyy}-${mo}-${dd}`, time: timeVal, isTomorrow };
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

  function renderProvenance(weather) {
    const el = document.getElementById('provenanceCard');
    if (!el) return;
    if (!weather) {
      el.className = 'provenance-card stale';
      el.innerHTML = '<strong>⚠️ Không kết nối được máy chủ dữ liệu thời tiết thực</strong>';
      return;
    }
    const fresh = weather.freshness || 'UNAVAILABLE';
    const rain = weather.rainfall_1h_mm != null ? `${weather.rainfall_1h_mm} mm/1h` : 'N/A';
    const tide = weather.tide_level_m != null ? `${Number(weather.tide_level_m).toFixed(2)} m` : 'N/A';
    const drain = weather.effective_drainage_mm_h != null ? `${weather.effective_drainage_mm_h} mm/h` : 'N/A';

    if (fresh === 'LIVE' || fresh === 'CACHED') {
      el.className = 'provenance-card live';
      el.innerHTML = `
        <div><strong>🌦️ Dữ liệu thực (${escapeHtml(fresh)})</strong> · Nguồn: ${escapeHtml(weather.provider || 'Open-Meteo')} + UTide/Phú An</div>
        <div>Mưa: <strong>${rain}</strong> · Triều: <strong>${tide}</strong> · C_drain: <strong>${drain}</strong></div>
      `;
    } else {
      el.className = 'provenance-card stale';
      el.innerHTML = `
        <div><strong>⚠️ Trạng thái: ${escapeHtml(fresh)} (Chỉ dùng dữ liệu thực, không tự chèn kịch bản giả)</strong></div>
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
      etaEl.style.color = r.blocked ? '#dc2626' : '#059669';
    }
    if (subEl) {
      const km = (r.distance_m / 1000).toFixed(2);
      subEl.textContent = `${km} km · ${r.blocked ? 'Tuyến so sánh bị ngập (không nên đi)' : r.label}`;
    }
    const navBtn = document.getElementById('btnStartGpsNav');
    if (navBtn) navBtn.disabled = Boolean(r.blocked);
  }

  async function runRouting() {
    const reqId = ++routeReqId;
    setRouteLoading(true);

    const veh = Auth.state.activeVehicle;
    const params = new URLSearchParams({
      veh: veh.display_name,
      tier: veh.tier,
      custom_h: String(veh.h_safe_m),
      alternatives: 'true',
    });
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
        fetch('/api/v1/flood-map?' + floodParams.toString(), { credentials: 'include' }),
      ]);
      if (reqId !== routeReqId) return;

      const data = await routeResp.json();
      if (reqId !== routeReqId) return;

      if (!routeResp.ok || data.status === 'INVALID_INPUT' || data.status === 'NO_SAFE_ROUTE') {
        renderProvenance(data.weather_forecast);
        routeList = [];
        mapCtrl.routeLayer.clearLayers();
        document.getElementById('routeBreakdownCard').style.display = 'none';
        document.getElementById('etaValue').textContent = data.status === 'NO_SAFE_ROUTE' ? 'Không có đường an toàn' : 'Lỗi đầu vào';
        document.getElementById('etaValue').style.color = '#dc2626';
        document.getElementById('etaSub').textContent = data.explanation || data.detail || 'Vui lòng chọn điểm trong Bình Thạnh hoặc giờ hiện tại..+6h.';
        const navBtn = document.getElementById('btnStartGpsNav');
        if (navBtn) navBtn.disabled = true;
        return;
      }

      renderProvenance(data.weather_forecast);
      lastVerifiedFloods = data.verified_floods || [];
      mapCtrl.renderVerifiedHazards(lastVerifiedFloods);

      routeList = [
        {
          ...data,
          label: data.is_rerouted ? 'An toàn (đã né ngập)' : 'Nhanh & An toàn',
          blocked: false,
        },
      ];
      if (data.comparison && data.comparison.coords && data.comparison.coords.length >= 2) {
        routeList.push({
          ...data.comparison,
          label: data.comparison.blocked ? `Ngập ${data.comparison.depth_cm} cm` : 'Tuyến thay thế',
          blocked: Boolean(data.comparison.blocked),
          latency_ms: data.latency_ms,
        });
      }
      selectRoute(0);
      if (navigatorCtrl.isRunning()) {
        navigatorCtrl.updateActiveRoute(routeList[0], lastVerifiedFloods);
      }

      if (mapResp.ok) {
        const fmap = await mapResp.json();
        if (reqId !== routeReqId) return;
        if (fmap.status === 'OK') mapCtrl.renderFloodMap(fmap);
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
    if (data.departure_time) document.getElementById('userDepartTime').value = data.departure_time;
    const foundVeh = Auth.state.vehicles.find(
      (v) => v.display_name.toLowerCase() === String(data.vehicle_name || '').toLowerCase()
    );
    if (foundVeh) await Auth.selectVehicleById(foundVeh.id, { silent: true, skipOnChange: true });
    showToast(`✨ ${data.origin_label} → ${data.dest_label} (${data.vehicle_name})`);
    await runRouting();
  }

  async function openDepartureAdvisor() {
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
            s.is_golden ? '#86efac' : '#e2e8f0'
          };background:${s.is_golden ? '#f0fdf4' : '#f8fafc'};margin-bottom:5px;flex-direction:row;justify-content:space-between">
            <span><strong>${escapeHtml(s.time)}</strong> ${s.is_golden ? '<span style="background:#059669;color:#fff;font-size:0.65rem;padding:1px 5px;border-radius:4px">GIỜ VÀNG</span>' : ''}</span>
            <span>ETA <strong>${s.eta_minutes}p</strong> · Ngập <strong>${s.max_flood_cm} cm</strong></span>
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
      : `⏳ Đã ghi nhận vào DB (${data.parsed.street}, ${data.parsed.depth_cm} cm). Cần ${data.required_quorum} người dùng độc lập xác thực${anomalyNote}.`;
    await runRouting();
  }

  function openPostTripFeedback(finishedRoute) {
    const modal = document.getElementById('feedbackModal');
    if (!modal) return;
    modal.dataset.routeJson = JSON.stringify({
      origin_lat: endpoints.origin.lat,
      origin_lon: endpoints.origin.lon,
      dest_lat: endpoints.dest.lat,
      dest_lon: endpoints.dest.lon,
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

  function bindEvents() {
    document.getElementById('btnTogglePanel').addEventListener('click', () => {
      document.getElementById('sidebarPanel').classList.toggle('collapsed');
    });
    document.getElementById('btnFindRoute').addEventListener('click', runRouting);
    document.getElementById('btnAiParse').addEventListener('click', runAiQuery);
    document.getElementById('aiQueryInput').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') runAiQuery();
    });
    document.getElementById('btnNowTime').addEventListener('click', () => {
      setDefaultNowTime();
      runRouting();
    });
    document.getElementById('userDepartTime').addEventListener('change', runRouting);
    document.getElementById('btnToggleFloodLayer').addEventListener('click', (e) => {
      floodVisible = !floodVisible;
      e.currentTarget.classList.toggle('active', floodVisible);
      mapCtrl.setFloodVisible(floodVisible);
    });
    document.getElementById('btnAdvisor').addEventListener('click', openDepartureAdvisor);
    document.getElementById('btnRealNews').addEventListener('click', openRealNewsModal);

    // Swap origin <-> destination
    document.getElementById('btnSwapEndpoints')?.addEventListener('click', () => {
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
          userGps = { lat: pos.coords.latitude, lon: pos.coords.longitude };
          endpoints.origin = { key: 'map', label: 'Vị trí hiện tại (GPS)', lat: userGps.lat, lon: userGps.lon };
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

  window.addEventListener('DOMContentLoaded', async () => {
    mapCtrl = createController('map');
    mapCtrl.map.on('click', (e) => {
      if (!pickingRole) return;
      const role = pickingRole;
      setPickingRole(null);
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
        runRouting();
      },
      onFinish: openPostTripFeedback,
    });

    Geo.attachAutocomplete({
      inputEl: document.getElementById('originInput'),
      dropdownEl: document.getElementById('originDropdown'),
      getSavedPlaces: () => Auth.state.savedPlaces,
      onSelect: (p) => {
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
    await Auth.init(runRouting);
    await runRouting();

    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/static/sw.js').catch(() => {});
    }
  });
})();
