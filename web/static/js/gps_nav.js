/* Real-world GPS Turn-by-Turn Navigation (watchPosition + Off-Route Reroute + Post-Trip Feedback) */
window.SmartRouteGpsNav = (function () {
  const { distanceM, bearingDeg, showToast } = window.SmartRouteMap;

  function speakVi(text) {
    if (!('speechSynthesis' in window)) return;
    try {
      window.speechSynthesis.cancel();
      const ut = new SpeechSynthesisUtterance(text);
      ut.lang = 'vi-VN';
      ut.rate = 1.05;
      window.speechSynthesis.speak(ut);
    } catch (_) {}
  }

  function describeTurn(prevBearing, nextBearing) {
    let delta = ((nextBearing - prevBearing + 540) % 360) - 180;
    if (Math.abs(delta) < 25) return 'Đi thẳng';
    if (delta >= 25 && delta < 130) return 'Rẽ phải';
    if (delta <= -25 && delta > -130) return 'Rẽ trái';
    return 'Quay đầu';
  }

  function createNavigator({ map, onOffRouteReroute, onFinish }) {
    let watchId = null;
    let activeRoute = null;
    let hazards = [];
    let alertedKeys = new Set();
    let gpsMarker = null;
    let lastRerouteAt = 0;

    function updateBanner(htmlText) {
      const el = document.getElementById('navInstructionBanner');
      if (!el) return;
      if (!htmlText) {
        el.style.display = 'none';
        el.textContent = '';
      } else {
        el.style.display = 'block';
        el.textContent = htmlText;
      }
    }

    function setNavButtonState(running) {
      const btn = document.getElementById('btnStartGpsNav');
      if (!btn) return;
      btn.classList.toggle('running', running);
      btn.textContent = running ? '⏹ Dừng dẫn đường GPS' : '🧭 Bắt đầu dẫn đường (GPS)';
    }

    function stop(askFeedback = false) {
      if (watchId !== null && navigator.geolocation) {
        navigator.geolocation.clearWatch(watchId);
        watchId = null;
      }
      if (gpsMarker && map.hasLayer(gpsMarker)) {
        map.removeLayer(gpsMarker);
        gpsMarker = null;
      }
      setNavButtonState(false);
      updateBanner('');
      const finishedRoute = activeRoute;
      activeRoute = null;
      if (askFeedback && finishedRoute && onFinish) {
        onFinish(finishedRoute);
      }
    }

    function start(routeObj, activeHazards) {
      if (!routeObj || !routeObj.coords || routeObj.coords.length < 2) {
        showToast('⚠️ Chưa có tuyến đường hợp lệ để dẫn đường.');
        return;
      }
      if (!navigator.geolocation) {
        showToast('⚠️ Trình duyệt không hỗ trợ GPS Geolocation.');
        return;
      }
      stop(false);
      activeRoute = routeObj;
      hazards = activeHazards || [];
      alertedKeys.clear();
      setNavButtonState(true);
      updateBanner('📡 Đang định vị GPS thực tế...');
      speakVi('Bắt đầu dẫn đường thực tế SmartRoute.');

      const puckIcon = L.divIcon({
        className: 'gps-puck',
        iconSize: [22, 22],
        iconAnchor: [11, 11],
        html: '<div style="width:20px;height:20px;border-radius:50%;background:#2563eb;border:3px solid #fff;box-shadow:0 0 0 4px rgba(37,99,235,0.28)"></div>',
      });

      watchId = navigator.geolocation.watchPosition(
        (pos) => {
          if (!activeRoute) return;
          const lat = pos.coords.latitude;
          const lon = pos.coords.longitude;
          if (!gpsMarker) {
            gpsMarker = L.marker([lat, lon], { icon: puckIcon, zIndexOffset: 1000 }).addTo(map);
          } else {
            gpsMarker.setLatLng([lat, lon]);
          }
          map.panTo([lat, lon], { animate: true });

          const coords = activeRoute.coords;
          // 1. Find nearest vertex along route
          let bestIdx = 0;
          let bestDist = Infinity;
          for (let i = 0; i < coords.length; i++) {
            const d = distanceM(lat, lon, coords[i][0], coords[i][1]);
            if (d < bestDist) {
              bestDist = d;
              bestIdx = i;
            }
          }

          // 2. Arrival check
          const destPt = coords[coords.length - 1];
          const distToDest = distanceM(lat, lon, destPt[0], destPt[1]);
          if (distToDest <= 35) {
            speakVi('Bạn đã đến đích an toàn. Vui lòng xác nhận tình trạng ngập tuyến vừa đi.');
            showToast('🎉 Đã đến đích!');
            stop(true);
            return;
          }

          // 3. Off-route auto reroute (> 45m from route, 15s cooldown)
          if (bestDist > 45 && Date.now() - lastRerouteAt > 15000) {
            lastRerouteAt = Date.now();
            updateBanner(`🔄 Đang đi lệch tuyến (${Math.round(bestDist)} m) — đang tự động tính lại đường...`);
            speakVi('Bạn đã đi lệch tuyến, đang tính lại lộ trình an toàn.');
            if (onOffRouteReroute) onOffRouteReroute(lat, lon);
            return;
          }

          // 4. Upcoming turn guidance
          const curPt = coords[bestIdx];
          const nextPt = coords[Math.min(coords.length - 1, bestIdx + 1)];
          const aheadPt = coords[Math.min(coords.length - 1, bestIdx + 3)];
          const b1 = bearingDeg(curPt[0], curPt[1], nextPt[0], nextPt[1]);
          const b2 = bearingDeg(nextPt[0], nextPt[1], aheadPt[0], aheadPt[1]);
          const turnCmd = describeTurn(b1, b2);
          const distStep = Math.round(distanceM(lat, lon, aheadPt[0], aheadPt[1]));
          updateBanner(`🧭 ${turnCmd} sau ~${distStep} m · Còn ${Math.round(distToDest)} m tới đích (GPS ±${Math.round(pos.coords.accuracy)} m)`);

          // 5. Real proximity flood hazard alerts
          hazards.forEach((h, idx) => {
            const key = `${h.lat.toFixed(4)},${h.lon.toFixed(4)},${idx}`;
            if (alertedKeys.has(key)) return;
            const d = distanceM(lat, lon, h.lat, h.lon);
            if (d <= 85) {
              alertedKeys.add(key);
              const depthCm = Math.round(h.depthCm ?? h.depth_cm ?? 20);
              if (navigator.vibrate) navigator.vibrate([350, 120, 350]);
              speakVi(`Cảnh báo! Phía trước ${Math.round(d)} mét có điểm ngập ${depthCm} xăng-ti-mét.`);
              showToast(`⚠️ Phía trước ${Math.round(d)} m có điểm ngập ${depthCm} cm!`, 4500);
            }
          });
        },
        (err) => {
          updateBanner(`⚠️ Không lấy được GPS (${err.message}). Cần HTTPS hoặc cấp quyền vị trí trên thiết bị.`);
        },
        { enableHighAccuracy: true, maximumAge: 3000, timeout: 10000 }
      );
    }

    function updateActiveRoute(routeObj, activeHazards) {
      if (watchId !== null) {
        activeRoute = routeObj;
        hazards = activeHazards || [];
      }
    }

    return {
      isRunning: () => watchId !== null,
      start,
      stop,
      updateActiveRoute,
    };
  }

  return { createNavigator };
})();
