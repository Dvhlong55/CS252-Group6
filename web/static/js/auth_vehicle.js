/* DB-backed Authentication, User Preferences, Saved Places & Vehicle Catalog manager */
window.SmartRouteAuth = (function () {
  const esc = window.SmartRouteMap.escapeHtml;
  const toast = window.SmartRouteMap.showToast;

  const state = {
    authenticated: false,
    user: null,
    canAccessDev: false,
    savedPlaces: [],
    vehicles: [],
    activeVehicle: {
      id: null,
      brand: 'Honda',
      model: 'Vision',
      display_name: 'Honda Vision',
      tier: 'SCOOTER_AUTO',
      h_safe_m: 0.2,
      h_safe_cm: 20,
    },
    onChange: null,
  };

  async function init(onChange) {
    state.onChange = onChange;
    await Promise.all([loadMe(), loadVehicles()]);
    syncActiveVehicleFromProfile();
    renderVehicleSummary();
    renderAuthHeader();
    return state;
  }

  async function loadMe() {
    try {
      const resp = await fetch('/api/v1/me', { credentials: 'include' });
      if (!resp.ok) return;
      const data = await resp.json();
      state.authenticated = Boolean(data.authenticated);
      state.user = data.user || null;
      state.canAccessDev = Boolean(data.can_access_dev);
      state.savedPlaces = data.saved_places || [];
    } catch (e) {
      console.warn('loadMe failed:', e);
    }
  }

  async function loadVehicles() {
    try {
      const resp = await fetch('/api/v1/vehicles', { credentials: 'include' });
      if (!resp.ok) return;
      const data = await resp.json();
      state.vehicles = data.vehicles || [];
    } catch (e) {
      console.warn('loadVehicles failed:', e);
    }
  }

  function syncActiveVehicleFromProfile() {
    if (state.user && state.user.default_vehicle_id) {
      const found = state.vehicles.find((v) => v.id === state.user.default_vehicle_id);
      if (found) {
        state.activeVehicle = found;
        return;
      }
    }
    const savedId = localStorage.getItem('sr_vehicle_id');
    if (savedId) {
      const found = state.vehicles.find((v) => v.id === savedId);
      if (found) {
        state.activeVehicle = found;
        return;
      }
    }
    const vision = state.vehicles.find(
      (v) => v.brand.toLowerCase() === 'honda' && v.model.toLowerCase().includes('vision')
    );
    if (vision) state.activeVehicle = vision;
  }

  function renderAuthHeader() {
    const btn = document.getElementById('btnAccount');
    if (btn) {
      btn.textContent = state.authenticated ? `👤 ${state.user.username}` : '👤 Đăng nhập';
    }
    const devLink = document.getElementById('devSwitchLink');
    if (devLink) {
      devLink.style.display = state.canAccessDev ? 'inline-flex' : 'none';
    }
  }

  function renderVehicleSummary() {
    const label = document.getElementById('activeVehicleText');
    if (label && state.activeVehicle) {
      label.textContent = `${state.activeVehicle.display_name} (≤ ${Math.round(state.activeVehicle.h_safe_m * 100)} cm)`;
    }
  }

  function renderVehicleList(filter = '') {
    const listEl = document.getElementById('vehicleListBox');
    if (!listEl) return;
    const q = filter.trim().toLowerCase();
    const items = q
      ? state.vehicles.filter((v) => v.display_name.toLowerCase().includes(q) || v.tier.toLowerCase().includes(q))
      : state.vehicles;
    if (!items.length) {
      listEl.innerHTML = '<div style="padding:12px;text-align:center;color:#64748b;font-size:0.78rem">Không tìm thấy xe. Bạn có thể thêm xe mới bên trên.</div>';
      return;
    }
    listEl.innerHTML = items
      .slice(0, 80)
      .map((v) => {
        const sel = state.activeVehicle && v.id === state.activeVehicle.id;
        return `<button type="button" class="dropdown-item" data-veh-id="${esc(v.id)}" style="border:1px solid ${
          sel ? '#2563eb' : '#e2e8f0'
        };background:${sel ? '#eff6ff' : '#fff'};margin-bottom:4px;flex-direction:row;justify-content:space-between;align-items:center">
          <span><strong>${esc(v.display_name)}</strong> <small>(${esc(v.tier)})</small></span>
          <span style="color:#2563eb;font-weight:700">${Math.round(v.h_safe_m * 100)} cm</span>
        </button>`;
      })
      .join('');
    listEl.querySelectorAll('[data-veh-id]').forEach((el) => {
      el.addEventListener('click', () => selectVehicleById(el.getAttribute('data-veh-id')));
    });
  }

  async function selectVehicleById(vehId, opts = {}) {
    const found = state.vehicles.find((v) => v.id === vehId);
    if (!found) return;
    state.activeVehicle = found;
    localStorage.setItem('sr_vehicle_id', found.id);
    renderVehicleSummary();
    renderVehicleList(document.getElementById('vehicleSearchInput')?.value || '');
    if (!opts.silent) {
      toast(`🛵 Đã chọn xe: ${found.display_name} (≤ ${Math.round(found.h_safe_m * 100)} cm)`);
    }
    if (state.authenticated) {
      await fetch('/api/v1/me/preferences', {
        method: 'PUT',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ default_vehicle_id: found.id }),
      });
    }
    if (state.onChange && !opts.skipOnChange) state.onChange();
  }

  async function addCustomVehicle(model, tier, hSafeCm) {
    const resp = await fetch('/api/v1/vehicles', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ brand: 'Tự nhập', model, tier, h_safe_cm: Number(hSafeCm) }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      toast('⚠️ ' + (data.detail || 'Không thêm được xe'));
      return;
    }
    const modelInp = document.getElementById('customVehModel');
    if (modelInp) modelInp.value = '';
    await loadVehicles();
    await selectVehicleById(data.vehicle.id, { silent: true });
    toast(`✅ Đã lưu xe "${data.vehicle.display_name}" vào cơ sở dữ liệu!`);
  }

  async function login(username, password) {
    const resp = await fetch('/api/v1/auth/login', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || 'Đăng nhập thất bại');
    await init(state.onChange);
    toast(`✅ Xin chào ${data.user.username}!`);
    if (state.onChange) state.onChange();
    return data.user;
  }

  async function register(username, password) {
    const resp = await fetch('/api/v1/auth/register', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password, preferred_lang: 'vi' }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || 'Đăng ký thất bại');
    await init(state.onChange);
    toast(`✅ Tạo tài khoản ${data.user.username} thành công!`);
    if (state.onChange) state.onChange();
    return data.user;
  }

  async function logout() {
    await fetch('/api/v1/auth/logout', { method: 'POST', credentials: 'include' });
    await init(state.onChange);
    toast('Đã đăng xuất.');
    if (state.onChange) state.onChange();
  }

  async function savePlace(label, address, latitude, longitude) {
    if (!state.authenticated) {
      toast('⚠️ Vui lòng đăng nhập để lưu địa điểm yêu thích.');
      return null;
    }
    const resp = await fetch('/api/v1/me/places', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ label, address, latitude, longitude }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      toast('⚠️ ' + (data.detail || 'Không lưu được địa điểm'));
      return null;
    }
    await loadMe();
    toast(`⭐ Đã lưu "${label}"`);
    return data.place;
  }

  return {
    state,
    init,
    loadMe,
    loadVehicles,
    renderVehicleList,
    selectVehicleById,
    addCustomVehicle,
    login,
    register,
    logout,
    savePlace,
  };
})();
