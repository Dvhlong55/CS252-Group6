"""Voice alert prompts and cross-platform Web Speech / Audio telemetry helpers.

Owner: Tran Duc Toan (25125091) - Group 06
Week 08: Vietnamese browser voice alert for Simulate Drive.
Week 09: Point-of-No-Return escape voice alerts, Vietnamese voice selector,
         Safari iOS synchronous audio/speech unlock, and multi-platform fallbacks.
"""

from __future__ import annotations

import json

# Exact prompt specified in Week 08 Task Division 2
POTHOLE_VOICE_ALERT_VI: str = (
    "Chú ý: Phía trước 50 mét có ổ gà ngập nước, vui lòng giảm tốc độ"
)


def get_pothole_voice_text(
    distance_m: int = 50, hazard_label: str = "ổ gà ngập nước"
) -> str:
    """Generate standardized Vietnamese voice alert text for lookahead warnings."""
    return f"Chú ý: Phía trước {distance_m} mét có {hazard_label}, vui lòng giảm tốc độ"


def get_point_of_no_return_voice_text(
    *,
    distance_to_junction_m: float | None = None,
    dh_dt_cm_per_min: float | None = None,
    escape_street: str | None = None,
    safety_buffer_s: float | None = None,
    critical: bool = True,
) -> str:
    """Build a natural Vietnamese Web Speech API (vi-VN) prompt for Point of No Return."""
    dist_str = (
        f"cách {max(10, int(round(distance_to_junction_m)))} mét"
        if distance_to_junction_m is not None
        else "phía trước"
    )
    rate_str = (
        f", nước đang dâng {dh_dt_cm_per_min:.1f} xăng-ti-mét mỗi phút"
        if dh_dt_cm_per_min is not None and dh_dt_cm_per_min > 0.05
        else ""
    )
    street_str = (
        f" sang đường {escape_street}" if escape_street else " ngay tại ngã tư cuối cùng"
    )
    if critical:
        return (
            f"Cảnh báo khẩn cấp! Đoạn trũng {dist_str} sắp vượt gầm xe{rate_str}. "
            f"Hãy rẽ thoát hiểm{street_str} để tránh kẹt ngập!"
        )
    buf_clause = (
        f", thời gian an toàn còn khoảng {max(1, int(round(safety_buffer_s / 60.0)))} phút"
        if safety_buffer_s is not None and safety_buffer_s > 0
        else ", thời gian an toàn rất ngắn"
    )
    return (
        f"Lưu ý an toàn: Phía trước {dist_str} nước đang lên{rate_str}"
        f"{buf_clause}. Cân nhắc rẽ sớm{street_str}."
    )


def generate_web_speech_script(
    text: str = POTHOLE_VOICE_ALERT_VI, rate: float = 1.05
) -> str:
    """Generate ready-to-inject JavaScript snippet using browser Web Speech API."""
    return f"""// Web Speech API Voice Synthesizer (Tiếng Việt)
function selectVietnameseVoice() {{
  if (!('speechSynthesis' in window)) return null;
  const voices = window.speechSynthesis.getVoices() || [];
  return (
    voices.find(v => v.lang && /^vi([_-]|$)/i.test(v.lang)) ||
    voices.find(v => v.name && /(vietnamese|tiếng việt|\b(an|nam|linh)\b)/i.test(v.name)) ||
    null
  );
}}

function playPotholeVoiceAlert() {{
  if ('speechSynthesis' in window) {{
    try {{
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance({json.dumps(text, ensure_ascii=False)});
      utterance.lang = 'vi-VN';
      utterance.rate = {rate};
      const viVoice = selectVietnameseVoice();
      if (viVoice) utterance.voice = viVoice;
      window.speechSynthesis.speak(utterance);
    }} catch (err) {{
      console.warn('Speech synthesis failed:', err);
    }}
  }}
}}"""


def generate_ios_audio_unlock_script() -> str:
    """Generate synchronous click-handler JS unlocking Web Audio & Speech on Safari iOS."""
    return """// Safari iOS synchronous audio + SpeechSynthesis unlock inside Start Navigation click
let _smartrouteAudioCtx = null;
function unlockMobileAudioAndSpeech() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (AudioCtx) {
      if (!_smartrouteAudioCtx) _smartrouteAudioCtx = new AudioCtx();
      if (_smartrouteAudioCtx.state === 'suspended') _smartrouteAudioCtx.resume();
      const buf = _smartrouteAudioCtx.createBuffer(1, 1, 22050);
      const src = _smartrouteAudioCtx.createBufferSource();
      src.buffer = buf;
      src.connect(_smartrouteAudioCtx.destination);
      src.start(0);
    }
  } catch (err) {
    console.warn('AudioContext unlock skipped:', err);
  }
  if ('speechSynthesis' in window) {
    try {
      const primer = new SpeechSynthesisUtterance(' ');
      primer.lang = 'vi-VN';
      primer.volume = 0;
      window.speechSynthesis.speak(primer);
    } catch (err) {
      console.warn('Speech primer skipped:', err);
    }
  }
}"""


def generate_mobile_telemetry_script() -> str:
    """Generate complete cross-platform mobile telemetry helper JS (GPS + Alerts)."""
    return (
        generate_ios_audio_unlock_script()
        + "\n\n"
        + generate_web_speech_script()
        + """

function detectMobilePlatform() {
  const ua = navigator.userAgent || '';
  const isIOS = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  if (isIOS) return 'ios';
  if (/Android/i.test(ua)) return 'android';
  return 'desktop';
}

function triggerCrossPlatformAlertFeedback(isCritical) {
  const platform = detectMobilePlatform();
  if (platform === 'android' && typeof navigator.vibrate === 'function') {
    try {
      navigator.vibrate(isCritical ? [400, 120, 400, 120, 600] : [200, 100, 200]);
    } catch (_) {}
  } else {
    document.body.classList.add(isCritical ? 'ios-flash-critical' : 'ios-flash-warning');
    setTimeout(() => {
      document.body.classList.remove('ios-flash-critical', 'ios-flash-warning');
    }, 1800);
    // Web Audio API beep fallback when vibration is unavailable (iOS Safari / Desktop)
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        if (!_smartrouteAudioCtx) _smartrouteAudioCtx = new AudioCtx();
        if (_smartrouteAudioCtx.state === 'suspended') _smartrouteAudioCtx.resume();
        const osc = _smartrouteAudioCtx.createOscillator();
        const gain = _smartrouteAudioCtx.createGain();
        osc.type = isCritical ? 'square' : 'sine';
        osc.frequency.value = isCritical ? 880 : 620;
        gain.gain.value = 0.08;
        osc.connect(gain);
        gain.connect(_smartrouteAudioCtx.destination);
        osc.start();
        osc.stop(_smartrouteAudioCtx.currentTime + (isCritical ? 0.35 : 0.18));
      }
    } catch (_) {}
  }
}
"""
    )
