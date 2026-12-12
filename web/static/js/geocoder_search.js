/* Real city-wide HCMC address search via /api/geocode + Saved Places + Top 10 Recent Locations */
window.SmartRouteGeocoder = (function () {
  const esc = window.SmartRouteMap.escapeHtml;
  const RECENT_KEY = 'smartroute_recent_places_v1';

  function loadRecents() {
    try {
      const list = JSON.parse(localStorage.getItem(RECENT_KEY) || '[]');
      return Array.isArray(list) ? list.slice(0, 10) : [];
    } catch (_) {
      return [];
    }
  }

  function saveRecent(item) {
    if (!item || !item.label || !Number.isFinite(Number(item.lat)) || !Number.isFinite(Number(item.lon))) return;
    try {
      const list = loadRecents();
      const idx = list.findIndex((x) => x.name === item.label || (Math.abs(x.lat - item.lat) < 0.0005 && Math.abs(x.lon - item.lon) < 0.0005));
      if (idx >= 0) {
        list[idx].count = (list[idx].count || 1) + 1;
        list[idx].lastUsedAt = Date.now();
      } else {
        list.unshift({ id: 'rp_' + Date.now(), name: item.label, subtitle: item.sub || '', lat: Number(item.lat), lon: Number(item.lon), count: 1, lastUsedAt: Date.now() });
      }
      localStorage.setItem(RECENT_KEY, JSON.stringify(list.slice(0, 10)));
    } catch (_) {}
  }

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
          saveRecent(picked);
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
      const recentMatches = loadRecents()
        .filter((l) => !qLower || (l.name || '').toLowerCase().includes(qLower))
        .map((l) => ({ label: l.name, sub: l.subtitle || 'Địa điểm gần đây', lat: l.lat, lon: l.lon, key: 'map', icon: '🕒' }));

      if (q.length < 2) {
        renderItems([...saved, ...recentMatches].slice(0, 10));
        return;
      }

      // Immediately show saved + recent matches while querying live geocoder
      const myReq = ++reqCounter;
      const merged = [...saved.filter((s) => s.label.toLowerCase().includes(qLower)), ...recentMatches];
      if (merged.length) renderItems(merged.slice(0, 8));

      try {
        const resp = await fetch(`/api/v1/geocode?q=${encodeURIComponent(q)}&limit=6`);
        if (!resp.ok || myReq !== reqCounter) return;
        const data = await resp.json();
        const remote = (data.candidates || []).map((c) => {
          const prov = (c.provider || data.provider || data.source || 'vietmap').toUpperCase();
          return {
            label: c.name || c.display_name || c.matched_address || '',
            sub: c.address || `${prov} · ${c.match_quality || 'address'}`,
            lat: c.lat ?? c.latitude,
            lon: c.lon ?? c.longitude,
            key: 'map',
            icon: '🗺️',
          };
        }).filter((it) => it.label && Number.isFinite(Number(it.lat)) && Number.isFinite(Number(it.lon)));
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

  return { parseCoords, attachAutocomplete, loadRecents, saveRecent };
})();
