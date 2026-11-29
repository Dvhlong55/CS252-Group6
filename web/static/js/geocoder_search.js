/* Real address search via PhotonGeocoder (/api/v1/geocode) + Saved Places + Quick Landmarks */
window.SmartRouteGeocoder = (function () {
  const esc = window.SmartRouteMap.escapeHtml;

  const QUICK_LANDMARKS = [
    { key: 'hang_xanh', name: 'Ngã tư Hàng Xanh', lat: 10.8016, lon: 106.7115 },
    { key: 'ftu2', name: 'ĐH Ngoại Thương CS2', lat: 10.8048, lon: 106.7176 },
    { key: 'hutech', name: 'ĐH HUTECH', lat: 10.8021, lon: 106.7145 },
    { key: 'landmark81', name: 'Landmark 81', lat: 10.7950, lon: 106.7218 },
    { key: 'ba_chieu', name: 'Chợ Bà Chiểu', lat: 10.8005, lon: 106.6974 },
    { key: 'ung_van_khiem', name: 'Đường Ung Văn Khiêm', lat: 10.8080, lon: 106.7180 },
    { key: 'bx_mien_dong', name: 'Bến xe Miền Đông', lat: 10.8143, lon: 106.7117 },
    { key: 'binh_trieu', name: 'Cầu Bình Triệu', lat: 10.8183, lon: 106.7134 },
    { key: 'thanh_da', name: 'Bán đảo Thanh Đa', lat: 10.8297, lon: 106.7360 },
  ];

  function parseCoords(text) {
    const m = String(text || '').trim().match(/^(-?\d+(?:\.\d+)?)\s*[,;]\s*(-?\d+(?:\.\d+)?)$/);
    if (!m) return null;
    const lat = Number(m[1]);
    const lon = Number(m[2]);
    return Math.abs(lat) <= 90 && Math.abs(lon) <= 180 ? { lat, lon } : null;
  }

  function attachAutocomplete({ inputEl, dropdownEl, onSelect, getSavedPlaces }) {
    let debounceTimer = null;
    let reqCounter = 0;

    function renderItems(items) {
      if (!items.length) {
        dropdownEl.innerHTML = '<div style="padding:8px;font-size:0.76rem;color:#64748b">Không tìm thấy địa chỉ tại Bình Thạnh. Hãy thử gõ tên đường hoặc chấm trên bản đồ.</div>';
        dropdownEl.style.display = 'block';
        return;
      }
      dropdownEl.innerHTML = items
        .map(
          (it, idx) => `<button type="button" class="dropdown-item" data-idx="${idx}">
            <span>${esc(it.icon || '📍')} <strong>${esc(it.label)}</strong></span>
            ${it.sub ? `<small>${esc(it.sub)}</small>` : ''}
          </button>`
        )
        .join('');
      dropdownEl.querySelectorAll('[data-idx]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const picked = items[Number(btn.getAttribute('data-idx'))];
          dropdownEl.style.display = 'none';
          inputEl.value = picked.label;
          onSelect(picked);
        });
      });
      dropdownEl.style.display = 'block';
    }

    async function search(rawQuery) {
      const q = (rawQuery || '').trim();
      const coords = parseCoords(q);
      if (coords) {
        renderItems([{ label: `${coords.lat.toFixed(5)}, ${coords.lon.toFixed(5)}`, lat: coords.lat, lon: coords.lon, key: 'map', icon: '🎯', sub: 'Tọa độ trực tiếp' }]);
        return;
      }

      const saved = (getSavedPlaces ? getSavedPlaces() : []).map((p) => ({
        label: p.label,
        sub: p.address || `${p.latitude.toFixed(4)}, ${p.longitude.toFixed(4)}`,
        lat: p.latitude,
        lon: p.longitude,
        key: 'map',
        icon: '⭐',
      }));

      const qLower = q.toLowerCase();
      const localMatches = QUICK_LANDMARKS.filter(
        (l) => !qLower || l.name.toLowerCase().includes(qLower)
      ).map((l) => ({ label: l.name, sub: 'Địa danh Bình Thạnh', lat: l.lat, lon: l.lon, key: l.key, icon: '📍' }));

      if (q.length < 3) {
        renderItems([...saved, ...localMatches].slice(0, 12));
        return;
      }

      // Immediately show saved + local matches while querying live PhotonGeocoder
      const myReq = ++reqCounter;
      const merged = [...saved.filter((s) => s.label.toLowerCase().includes(qLower)), ...localMatches];
      if (merged.length) renderItems(merged.slice(0, 8));

      try {
        const resp = await fetch(`/api/v1/geocode?q=${encodeURIComponent(q)}&limit=6`);
        if (!resp.ok || myReq !== reqCounter) return;
        const data = await resp.json();
        const remote = (data.candidates || []).map((c) => ({
          label: c.matched_address,
          sub: `OSM Photon · ${c.match_quality || 'address'}`,
          lat: c.latitude,
          lon: c.longitude,
          key: 'map',
          icon: '🗺️',
        }));
        renderItems([...merged.slice(0, 3), ...remote].slice(0, 10));
      } catch (e) {
        if (!merged.length) renderItems([]);
      }
    }

    inputEl.addEventListener('focus', () => search(inputEl.value));
    inputEl.addEventListener('input', () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => search(inputEl.value), 300);
    });
    document.addEventListener('click', (ev) => {
      if (!inputEl.parentElement.contains(ev.target)) {
        dropdownEl.style.display = 'none';
      }
    });
  }

  return { QUICK_LANDMARKS, parseCoords, attachAutocomplete };
})();
