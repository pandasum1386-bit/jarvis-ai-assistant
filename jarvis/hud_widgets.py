"""Custom holographic J.A.R.V.I.S. Core widget matched to J.A.R.V.I.S..webp with talking animation."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

STATE_COLORS = {
    "NOMINAL": QColor(56, 189, 248),     # Light blue
    "AGENT": QColor(255, 107, 107),      # Light red
    "THINKING": QColor(56, 189, 248),
    "SCANNING": QColor(255, 190, 26),
    "EXECUTING": QColor(255, 107, 107),  # Red gradient while Agent executing
    "LISTENING": QColor(90, 220, 255),
    "SPEAKING": QColor(56, 189, 248),
    "ERROR": QColor(255, 82, 82),
}


class ArcReactorWidget(QWidget):
    """Animated J.A.R.V.I.S. holographic core (matched to J.A.R.V.I.S..webp) with live mic-level reaction."""

    def __init__(self, parent: QWidget | None = None, size: int = 240, show_label: bool = True) -> None:
        super().__init__(parent)
        self._state = "NOMINAL"
        self._watching = False
        self._agent_on = False
        self._mic_level = 0.0
        self._smooth_lvl = 0.0
        self._voice_phase = 0.0
        self._angle = 0.0
        self._pulse = 0.0
        self._show_label = show_label
        self._theme_start = QColor("#38bdf8")  # Light blue default
        self._theme_end = QColor("#0d47a1")    # Deep blue default
        self._agent_start = QColor("#ff6b6b")  # Light red default
        self._agent_end = QColor("#8e0000")    # Deep red default
        self._code_start = QColor("#4ade80")   # Light emerald green default
        self._code_end = QColor("#065f46")     # Deep forest green default
        # Agent Mode smooth expansion, space-rift tear & looking red-orange pixel eye
        self._agent_t = 0.0
        self._rift_open = 0.0
        self._eye_gx = 0.0
        self._eye_gy = 0.0
        self._eye_tx = 0.0
        self._eye_ty = 0.0
        self._eye_cd = 1.6
        self._blink_t = 0.0
        self._blink_cd = 3.8
        # Code Mode green core, vertical space rift & spinning ancient Chinese green pixel sword
        self._code_on = False
        self._code_t = 0.0
        self._code_rift_open = 0.0
        self._sword_t = 0.0
        # Drifting constellation / mind-map star nodes: [x(0..1), y(0..1), vx, vy, radius, color_mix]
        import random as _rnd

        rng = _rnd.Random(42)
        self._rift_jags = [(-1.0 + i * 0.125, (rng.random() - 0.5) * 0.22) for i in range(17)]
        self._stars = [
            [
                rng.random(),
                rng.random(),
                -0.0018 - rng.random() * 0.0022,  # gentle drift leftward
                (rng.random() - 0.5) * 0.0018,    # subtle multi-direction drift
                1.6 + rng.random() * 2.4,
                rng.random(),
            ]
            for _ in range(28)
        ]
        self.setMinimumSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._last_tick_ts = 0.0
        self._fps_ms = 16
        self._timer = QTimer(self)
        self._timer.setInterval(self._fps_ms)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_fps(self, fps: int) -> None:
        clamped = max(30, min(165, int(fps or 60)))
        self._fps_ms = max(6, int(round(1000.0 / clamped)))
        if self._timer.interval() != self._fps_ms:
            self._timer.setInterval(self._fps_ms)

    def set_theme_colors(self, normal_start: str, normal_end: str, agent_start: str, agent_end: str) -> None:
        self._theme_start = QColor(normal_start or "#38bdf8")
        self._theme_end = QColor(normal_end or "#0d47a1")
        self._agent_start = QColor(agent_start or "#ff6b6b")
        self._agent_end = QColor(agent_end or "#8e0000")
        if self.isVisible():
            self.update()

    def set_state(self, state: str) -> None:
        self._state = state.upper() if state else "NOMINAL"
        if self._timer.interval() != self._fps_ms:
            self._timer.setInterval(self._fps_ms)
        if self.isVisible():
            self.update()

    def set_watching(self, watching: bool) -> None:
        self._watching = bool(watching)
        if self.isVisible():
            self.update()

    def replay_agent_rift(self) -> None:
        """Replay the center space-rift tear & pixel eye opening animation (used when switching to Small Orb)."""
        self._rift_open = 0.0
        self._blink_t = 0.0
        if self.isVisible():
            self.update()

    def replay_code_rift(self) -> None:
        """Replay the vertical green space-rift tear & spinning ancient Chinese pixel sword animation."""
        self._code_rift_open = 0.0
        self._sword_t = 0.0
        if self.isVisible():
            self.update()

    def set_agent_mode(self, enabled: bool) -> None:
        new_val = bool(enabled)
        if new_val and not self._agent_on:
            self._rift_open = 0.0
            self._blink_t = 0.0
        self._agent_on = new_val
        if new_val:
            self._code_on = False
        if self.isVisible():
            self.update()

    def set_code_mode(self, enabled: bool) -> None:
        new_val = bool(enabled)
        if new_val and not self._code_on:
            self._code_rift_open = 0.0
            self._sword_t = 0.0
        self._code_on = new_val
        if new_val:
            self._agent_on = False
        if self.isVisible():
            self.update()

    def set_voice_chat_active(self, active: bool) -> None:
        self._voice_chat_on = bool(active)
        if self.isVisible():
            self.update()

    def set_mic_level(self, level: float) -> None:
        self._mic_level = max(0.0, min(1.0, float(level)))
        if self.isVisible():
            self.update()

    def state(self) -> str:
        return self._state

    def _tick(self) -> None:
        if not self.isVisible():
            self._last_tick_ts = 0.0
            return
        import time as _t

        now = _t.monotonic()
        if self._last_tick_ts <= 0.0:
            dt_sec = 0.033
        else:
            dt_sec = min(0.08, max(0.008, now - self._last_tick_ts))
        self._last_tick_ts = now
        dt_scale = dt_sec / 0.033

        speed = 0.95
        if self._state in ("THINKING", "EXECUTING", "SPEAKING"):
            speed = 2.4
        elif self._state == "SCANNING":
            speed = 3.2
        elif self._state == "LISTENING":
            speed = 1.9 + self._smooth_lvl * 2.2
        elif self._agent_on:
            speed = 1.45
        self._angle = (self._angle + speed * dt_scale) % 360.0
        self._pulse = (self._pulse + 0.075 * dt_scale * (1.3 if speed > 1.6 else 1.0)) % (math.pi * 2)
        if self._state != "LISTENING" and self._mic_level > 0.0:
            self._mic_level = max(0.0, self._mic_level - 0.08)

        # Drift constellation mind-map stars smoothly leftward & across
        for st in self._stars:
            st[0] = (st[0] + st[2] * dt_scale) % 1.0
            st[1] = (st[1] + st[3] * dt_scale) % 1.0

        # Smoothly ease Agent Mode core expansion, space-rift tear, eye gaze & blink
        target_a = 1.0 if self._agent_on else 0.0
        self._agent_t += (target_a - self._agent_t) * min(1.0, 0.14 * dt_scale)
        if self._agent_on:
            self._rift_open = min(1.0, self._rift_open + dt_sec * 1.45)
            self._eye_cd -= dt_sec
            if self._eye_cd <= 0.0:
                import random as _rnd

                self._eye_tx = _rnd.uniform(-0.82, 0.82)
                self._eye_ty = _rnd.uniform(-0.35, 0.35)
                self._eye_cd = _rnd.uniform(1.1, 2.4)
            self._eye_gx += (self._eye_tx - self._eye_gx) * min(1.0, dt_sec * 4.2)
            self._eye_gy += (self._eye_ty - self._eye_gy) * min(1.0, dt_sec * 4.2)
            self._blink_cd -= dt_sec
            if self._blink_cd <= 0.0:
                self._blink_t = 1.0
                self._blink_cd = 3.8
            elif self._blink_t > 0.0:
                self._blink_t = max(0.0, self._blink_t - dt_sec * 5.2)
        else:
            self._rift_open = max(0.0, self._rift_open - dt_sec * 2.5)
            self._blink_t = 0.0

        # Smoothly ease Code Mode green core, vertical space-rift tear & spinning pixel sword
        target_c = 1.0 if getattr(self, "_code_on", False) else 0.0
        self._code_t += (target_c - self._code_t) * min(1.0, 0.14 * dt_scale)
        if getattr(self, "_code_on", False):
            self._code_rift_open = min(1.0, self._code_rift_open + dt_sec * 1.45)
            self._sword_t = min(1.0, self._sword_t + dt_sec * 0.88)
        else:
            self._code_rift_open = max(0.0, self._code_rift_open - dt_sec * 2.5)
            self._sword_t = max(0.0, self._sword_t - dt_sec * 2.5)

        # Smoothly ease voice energy so waveform and ring breathing never stutter
        target_lvl = self._mic_level if self._state == "LISTENING" else (0.55 + 0.25 * math.sin(self._pulse * 2.2) if self._state == "SPEAKING" else 0.0)
        self._smooth_lvl += (target_lvl - self._smooth_lvl) * min(1.0, 0.28 * dt_scale)
        if self._smooth_lvl > 0.01 or self._state in ("LISTENING", "SPEAKING"):
            self._voice_phase = (self._voice_phase + (0.18 + self._smooth_lvl * 0.24) * dt_scale) % (math.pi * 20.0)
        self.update()

    def _lerp_col(self, c1: QColor, c2: QColor, t: float, alpha: int = 255) -> QColor:
        t = max(0.0, min(1.0, t))
        return QColor(
            int(c1.red() * (1 - t) + c2.red() * t),
            int(c1.green() * (1 - t) + c2.green() * t),
            int(c1.blue() * (1 - t) + c2.blue() * t),
            max(0, min(255, alpha)),
        )

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        dim = min(w, h)
        cx, cy = w / 2.0, h / 2.0
        lvl = max(0.0, self._smooth_lvl)
        at = self._agent_t
        ct = getattr(self, "_code_t", 0.0)
        if getattr(self, "_code_on", False):
            t_start, t_end = self._code_start, self._code_end
        elif self._agent_on:
            t_start, t_end = self._agent_start, self._agent_end
        else:
            t_start, t_end = self._theme_start, self._theme_end
        base_color = self._lerp_col(
            self._lerp_col(
                self._theme_start if self._state == "NOMINAL" else STATE_GLOW_COLORS.get(self._state, self._theme_start),
                QColor("#ff4238"),
                at,
            ),
            QColor("#4ade80"),
            ct,
        )
        pulse_val = (math.sin(self._pulse) + 1.0) * 0.5
        # Core circle visibly expands into deep crimson in Agent Mode, or emerald green in Code Mode
        r = dim * (0.405 + pulse_val * 0.008 + lvl * 0.018) * (1.0 + 0.088 * at + 0.045 * ct)

        # Constellation / Mind-Map Star Network backdrop for HUD Center Core (keeps Small Orb Mark 85 look)
        if dim >= 150:
            max_dist = dim * 0.34
            pts = [(st[0] * w, st[1] * h, st[4], st[5]) for st in self._stars]
            for i in range(len(pts)):
                x1, y1, _r1, m1 = pts[i]
                for j in range(i + 1, len(pts)):
                    x2, y2, _r2, _m2 = pts[j]
                    dx, dy = x2 - x1, y2 - y1
                    d2 = dx * dx + dy * dy
                    if d2 < max_dist * max_dist:
                        dist = math.sqrt(d2)
                        alpha = int((1.0 - dist / max_dist) * (115 + 30 * at))
                        c_line = self._lerp_col(t_start, t_end, m1, alpha)
                        p.setPen(QPen(c_line, 1.0))
                        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
            p.setPen(Qt.PenStyle.NoPen)
            for idx, (x1, y1, sr, m1) in enumerate(pts):
                c_nd = self._lerp_col(t_start, QColor("#ff9234") if (self._agent_on and idx % 3 == 0) else t_end, m1, 255)
                p.setBrush(QColor(c_nd.red(), c_nd.green(), c_nd.blue(), 82))
                if idx % 2 == 0:
                    sq = sr * 2.4
                    p.drawRect(QRectF(x1 - sq / 2.0, y1 - sq / 2.0, sq, sq))
                    p.setBrush(QColor(min(255, c_nd.red() + 75), min(255, c_nd.green() + 65), min(255, c_nd.blue() + 55), 240))
                    inner_sq = max(2.0, sr * 1.25)
                    p.drawRect(QRectF(x1 - inner_sq / 2.0, y1 - inner_sq / 2.0, inner_sq, inner_sq))
                else:
                    p.drawEllipse(QPointF(x1, y1), sr * 2.1, sr * 2.1)
                    p.setBrush(QColor(min(255, c_nd.red() + 65), min(255, c_nd.green() + 55), min(255, c_nd.blue() + 45), 230))
                    p.drawEllipse(QPointF(x1, y1), sr, sr)

        # 1. Ambient holographic aura (turns fiery crimson-orange & expands in Agent Mode)
        aura_r = r * (1.26 + lvl * 0.14 + 0.06 * at)
        glow = QRadialGradient(QPointF(cx, cy), aura_r)
        glow_col = QColor(base_color)
        glow_col.setAlpha(int(64 + pulse_val * 46 + lvl * 75 + 48 * at))
        glow.setColorAt(0.0, glow_col)
        glow.setColorAt(0.58, self._lerp_col(QColor(base_color.red(), base_color.green(), base_color.blue(), 34), QColor(180, 18, 22, 68), at, int(34 + 34 * at)))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(glow)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), aura_r, aura_r)

        # 2. Circular housing (Deep obsidian-teal normally -> Deep Crimson in Agent Mode)
        housing = QRadialGradient(QPointF(cx, cy), r)
        housing.setColorAt(0.0, self._lerp_col(self._lerp_col(QColor(6, 28, 40), QColor(92, 10, 16), at), QColor(10, 68, 42), ct, 242))
        housing.setColorAt(0.70, self._lerp_col(self._lerp_col(QColor(4, 18, 28), QColor(48, 5, 10), at), QColor(5, 38, 24), ct, 245))
        housing.setColorAt(1.0, self._lerp_col(self._lerp_col(QColor(3, 12, 20), QColor(24, 2, 5), at), QColor(3, 18, 12), ct, 250))
        p.setBrush(housing)
        p.setPen(QPen(QColor(base_color.red(), base_color.green(), base_color.blue(), int(130 + 80 * max(at, ct))), max(1.0, r * (0.018 + 0.008 * max(at, ct)))))
        p.drawEllipse(QPointF(cx, cy), r * 0.96, r * 0.96)

        # 3. Outer glowing stabilizer arcs (cyan normally -> scarlet-orange in Agent -> bright mint-green in Code)
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle * 0.45)
        outer_c = self._lerp_col(self._lerp_col(QColor(115, 242, 255), QColor(255, 96, 56), at), QColor(134, 239, 172), ct, int(215 + lvl * 40))
        outer_pen = QPen(outer_c, max(2.2, r * 0.048))
        outer_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(outer_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        outer_rect = QRectF(-r * 0.96, -r * 0.96, r * 1.92, r * 1.92)
        p.drawArc(outer_rect, int(18 * 16), int(146 * 16))
        p.drawArc(outer_rect, int(196 * 16), int(142 * 16))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._lerp_col(self._lerp_col(QColor(145, 248, 255), QColor(255, 168, 72), at), QColor(187, 247, 208), ct, 225))
        for k in range(4):
            a = math.radians(171 + k * 4.5)
            p.drawEllipse(QPointF(math.cos(a) * r * 0.96, math.sin(a) * r * 0.96), max(1.0, r * 0.016), max(1.0, r * 0.016))
        p.restore()

        # 4. Precision radial tick ring (48 crisp ticks)
        p.save()
        p.translate(cx, cy)
        p.rotate(-self._angle * 0.35)
        tick_count = 48 if dim >= 110 else 24
        for i in range(tick_count):
            ang = i * (360.0 / tick_count)
            p.save()
            p.rotate(ang)
            major = i % 4 == 0
            tc = self._lerp_col(
                self._lerp_col(base_color, QColor(255, 128, 52), at if major else at * 0.4),
                QColor(134, 239, 172) if major else QColor(52, 211, 153),
                ct,
                210 if major else 110,
            )
            p.setPen(QPen(tc, max(1.0, r * (0.018 if major else 0.011))))
            p.drawLine(QPointF(0, -r * 0.83), QPointF(0, -r * (0.91 if major else 0.88)))
            p.restore()
        p.restore()

        # 5. Thick segmented energy ring (sky-blue -> crimson-red -> deep emerald green)
        p.save()
        p.translate(cx, cy)
        p.rotate(-self._angle * 1.15)
        seg_c = self._lerp_col(self._lerp_col(QColor(38, 175, 255), QColor(215, 28, 34), at), QColor(16, 148, 86), ct, int(175 + pulse_val * 55 + lvl * 35))
        seg_pen = QPen(seg_c, max(3.2, r * 0.095))
        seg_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(seg_pen)
        seg_rect = QRectF(-r * 0.75, -r * 0.75, r * 1.50, r * 1.50)
        p.drawArc(seg_rect, int(15 * 16), int(155 * 16))
        p.drawArc(seg_rect, int(195 * 16), int(130 * 16))
        p.restore()

        # 6. Accent arc + 4 indicator dots (gold -> fiery orange -> bright jade green)
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle * 0.6)
        amb_c = self._lerp_col(self._lerp_col(QColor(248, 194, 58), QColor(255, 148, 38), at), QColor(74, 222, 128), ct, 235)
        amber_pen = QPen(amb_c, max(1.6, r * 0.028))
        amber_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(amber_pen)
        amb_rect = QRectF(-r * 0.66, -r * 0.66, r * 1.32, r * 1.32)
        p.drawArc(amb_rect, int(145 * 16), int(72 * 16))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._lerp_col(self._lerp_col(QColor(255, 206, 72), QColor(255, 198, 64), at), QColor(187, 247, 208), ct, 240))
        for k in range(4):
            a = math.radians(-115 + k * 16)
            p.drawEllipse(QPointF(math.cos(a) * r * 0.65, math.sin(a) * r * 0.65), max(1.2, r * 0.022), max(1.2, r * 0.022))
        p.restore()

        # 7. Inner glowing ring (white-cyan -> hot orange-crimson -> soft mint green)
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle * 1.5)
        in_c = self._lerp_col(self._lerp_col(QColor(215, 250, 255), QColor(255, 128, 82), at), QColor(187, 247, 208), ct, 240)
        inner_pen = QPen(in_c, max(1.5, r * 0.03))
        inner_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(inner_pen)
        in_rect = QRectF(-r * 0.60, -r * 0.60, r * 1.20, r * 1.20)
        p.drawArc(in_rect, int(12 * 16), int(156 * 16))
        p.drawArc(in_rect, int(192 * 16), int(156 * 16))
        p.restore()

        # Live talking radial wave bars around inner ring (ONLY in Voice Chat state)
        if getattr(self, "_voice_chat_on", False) and lvl > 0.02:
            p.save()
            p.translate(cx, cy)
            bar_n = 28
            for i in range(bar_n):
                ang = (i / bar_n) * math.pi * 2.0 + self._angle * 0.04
                wave = 0.45 + 0.55 * abs(math.sin(self._pulse * 2.4 + i * 0.7))
                bar_len = r * (0.035 + lvl * 0.12 * wave)
                wc = self._lerp_col(self._lerp_col(QColor(135, 248, 255), QColor(255, 128, 52), at), QColor(74, 222, 128), ct, int(160 + lvl * 90))
                p.setPen(QPen(wc, max(1.2, r * 0.018)))
                p.drawLine(
                    QPointF(math.cos(ang) * r * 0.60, math.sin(ang) * r * 0.60),
                    QPointF(math.cos(ang) * (r * 0.60 + bar_len), math.sin(ang) * (r * 0.60 + bar_len)),
                )
            p.restore()

        # Static geometric reticle
        base_r = dim * 0.405 * (1.0 + 0.088 * at + 0.045 * ct)
        p.setPen(QPen(self._lerp_col(self._lerp_col(QColor(72, 188, 232), QColor(255, 92, 58), at), QColor(74, 222, 128), ct, 70), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), base_r * 0.40, base_r * 0.40)
        p.drawEllipse(QPointF(cx, cy), base_r * 0.25, base_r * 0.25)

        # 8. Center: Agent horizontal rift + eye OR Code vertical rift + ancient Chinese green pixel sword OR Normal "KAUL" text
        ro = self._rift_open
        cro = getattr(self, "_code_rift_open", 0.0)
        if cro > 0.04 and ro <= 0.04:
            # Fade out text smoothly as the vertical green space rift tears open
            if cro < 0.50:
                from .ui_icons import KAUL_SHORT_NAME, load_kaul_font

                t_alpha = int(255 * (1.0 - cro / 0.50))
                font = QFont(load_kaul_font(), 10, QFont.Weight.Bold)
                font.setPointSizeF(max(5.5, base_r * 0.165))
                p.setFont(font)
                p.setPen(QColor(210, 255, 225, t_alpha))
                p.drawText(QRectF(cx - base_r * 0.56, cy - base_r * 0.18, base_r * 1.12, base_r * 0.36), Qt.AlignmentFlag.AlignCenter, KAUL_SHORT_NAME)

            # Vertical jagged pixel space rift tearing straight down the middle of the green core
            ease_c = 1.0 - (1.0 - cro) ** 2.6
            rift_hh = base_r * 0.72 * ease_c
            rift_hw = max(2.0, base_r * 0.22 * ease_c)
            p.setPen(Qt.PenStyle.NoPen)
            pix = max(2.0, round(base_r * 0.040))
            for ny, jx in self._rift_jags:
                py = cy + ny * rift_hh
                px = cx + jx * base_r * 0.28
                profile = max(0.08, 1.0 - (ny * ny) * 0.90)
                bw = max(pix, rift_hw * profile)
                # Outer mint-jade rim
                p.setBrush(QColor(74, 222, 128, int(210 * ease_c)))
                p.drawRect(QRectF(px - bw - pix * 0.55, py - pix * 0.72, (bw + pix * 0.55) * 2.0, pix * 1.44))
                # Deep emerald middle rim
                p.setBrush(QColor(6, 95, 70, int(245 * ease_c)))
                p.drawRect(QRectF(px - bw - pix * 0.18, py - pix * 0.64, (bw + pix * 0.18) * 2.0, pix * 1.28))
                # Abyss forest-black void inside vertical rift
                p.setBrush(QColor(2, 12, 8, 250))
                p.drawRect(QRectF(px - bw * 0.84, py - pix * 0.58, bw * 1.68, pix * 1.16))

            # Ancient Chinese green pixel sword (中國古風綠色像素劍): flies out, spins 360°, plants into the core!
            st_sw = getattr(self, "_sword_t", 0.0)
            if st_sw > 0.05:
                if st_sw < 0.72:
                    fly = st_sw / 0.72
                    # Fly upward out of the rift and spin one full circle (360°)
                    sword_y = cy - math.sin(fly * math.pi) * base_r * 0.42
                    sword_ang = fly * 360.0 + 18.0 * fly
                    sword_sc = 0.35 + 0.65 * (1.0 - (1.0 - fly) ** 2.2)
                else:
                    settle = (st_sw - 0.72) / 0.28
                    ease_s = 1.0 - (1.0 - settle) ** 3
                    # Drop crisply downward and plant slightly angled into the center/top of the core
                    sword_y = cy - (1.0 - ease_s) * base_r * 0.16 + ease_s * base_r * 0.04
                    sword_ang = 18.0 - ease_s * 6.0  # crisp heroic slant planted on the orb
                    sword_sc = 1.0

                p.save()
                p.translate(cx, sword_y)
                p.rotate(sword_ang)
                sp = max(2.0, base_r * 0.058 * sword_sc)
                p.setPen(Qt.PenStyle.NoPen)

                # Soft emerald blade aura
                blade_aura = QRadialGradient(QPointF(0, 0), sp * 7.5)
                blade_aura.setColorAt(0.0, QColor(74, 222, 128, 125))
                blade_aura.setColorAt(1.0, QColor(0, 0, 0, 0))
                p.setBrush(blade_aura)
                p.drawEllipse(QPointF(0, 0), sp * 7.5, sp * 7.5)

                # Double-edged Chinese Jian pixel blade (pointing downward into the core)
                for by_i in range(0, 12):
                    by = by_i * sp
                    half_w = sp * (1.05 if by_i < 9 else (0.75 if by_i == 9 else (0.45 if by_i == 10 else 0.18)))
                    p.setBrush(QColor(34, 197, 94, 248))
                    p.drawRect(QRectF(-half_w, by, half_w * 2.0, sp + 0.35))
                    # Bright mint-white center spine ridge
                    if by_i < 10:
                        p.setBrush(QColor(220, 252, 231, 245))
                        p.drawRect(QRectF(-sp * 0.32, by, sp * 0.64, sp + 0.35))

                # Classical upturned cloud-scroll crossguard (古風如意雲紋護手)
                p.setBrush(QColor(134, 239, 172, 250))
                p.drawRect(QRectF(-sp * 3.1, -sp * 0.9, sp * 6.2, sp * 1.1))
                p.setBrush(QColor(6, 95, 70, 250))
                p.drawRect(QRectF(-sp * 2.4, -sp * 0.65, sp * 4.8, sp * 0.65))
                # Upturned wingtips on guard
                p.setBrush(QColor(187, 247, 208, 250))
                p.drawRect(QRectF(-sp * 3.4, -sp * 1.65, sp * 0.95, sp * 0.95))
                p.drawRect(QRectF(sp * 2.45, -sp * 1.65, sp * 0.95, sp * 0.95))

                # Deep forest-green wrapped hilt
                for hy_i in range(1, 5):
                    p.setBrush(QColor(6, 78, 59, 250) if hy_i % 2 == 1 else QColor(22, 163, 74, 245))
                    p.drawRect(QRectF(-sp * 0.72, -sp * (0.9 + hy_i * 0.95), sp * 1.44, sp * 0.95))

                # Jade pommel ring at top
                p.setBrush(QColor(134, 239, 172, 250))
                p.drawRect(QRectF(-sp * 1.15, -sp * 6.0, sp * 2.3, sp * 1.2))
                p.setBrush(QColor(4, 24, 16, 250))
                p.drawRect(QRectF(-sp * 0.55, -sp * 5.65, sp * 1.1, sp * 0.55))

                # Fluttering green silk sword tassel (飄動劍穗)
                sway = math.sin(self._pulse * 2.2) * sp * 1.1
                p.setBrush(QColor(74, 222, 128, 235))
                p.drawRect(QRectF(sp * 1.1 + sway * 0.4, -sp * 5.4, sp * 0.65, sp * 1.9))
                p.setBrush(QColor(187, 247, 208, 225))
                p.drawRect(QRectF(sp * 1.25 + sway * 0.8, -sp * 3.7, sp * 0.72, sp * 2.1))

                p.restore()
        elif ro > 0.04:
            # Fade out text smoothly as the space rift tears open
            if ro < 0.55:
                from .ui_icons import KAUL_SHORT_NAME, load_kaul_font

                t_alpha = int(255 * (1.0 - ro / 0.55))
                font = QFont(load_kaul_font(), 10, QFont.Weight.Bold)
                font.setPointSizeF(max(5.5, base_r * 0.165))
                p.setFont(font)
                p.setPen(QColor(255, 220, 210, t_alpha))
                p.drawText(QRectF(cx - base_r * 0.56, cy - base_r * 0.18, base_r * 1.12, base_r * 0.36), Qt.AlignmentFlag.AlignCenter, KAUL_SHORT_NAME)

            # Tear open the jagged horizontal pixel space rift inside the crimson core
            ease_ro = 1.0 - (1.0 - ro) ** 2.6
            rift_hw = base_r * 0.68 * ease_ro
            blink_scale = 1.0 - (math.sin(self._blink_t * math.pi) * 0.92 if self._blink_t > 0.0 else 0.0)
            rift_hh = max(2.0, base_r * 0.29 * ease_ro * blink_scale)

            # Outer fiery scarlet-orange rift aura + jagged dark abyss void
            p.setPen(Qt.PenStyle.NoPen)
            pix = max(2.0, round(base_r * 0.042))
            for nx, jy in self._rift_jags:
                px = cx + nx * rift_hw
                py = cy + jy * base_r * 0.35
                profile = max(0.08, 1.0 - (nx * nx) * 0.92)
                bh = max(pix, rift_hh * profile)
                # Outer ember-orange jagged rim
                p.setBrush(QColor(255, 108, 36, int(220 * ease_ro)))
                p.drawRect(QRectF(px - pix * 0.72, py - bh - pix * 0.55, pix * 1.44, (bh + pix * 0.55) * 2.0))
                # Deep crimson-red middle rim
                p.setBrush(QColor(196, 18, 22, int(245 * ease_ro)))
                p.drawRect(QRectF(px - pix * 0.64, py - bh - pix * 0.18, pix * 1.28, (bh + pix * 0.18) * 2.0))
                # Abyss void inside the torn space rift
                p.setBrush(QColor(12, 0, 2, 250))
                p.drawRect(QRectF(px - pix * 0.58, py - bh * 0.86, pix * 1.16, bh * 1.72))

            # Looking Red-Orange Pixel Eye inside the rift!
            if ease_ro > 0.28 and blink_scale > 0.22:
                eye_fade = min(1.0, (ease_ro - 0.28) / 0.42)
                iris_r = base_r * 0.205 * eye_fade
                gx = cx + self._eye_gx * base_r * 0.22
                gy = cy + self._eye_gy * base_r * 0.075
                # Pixelated glowing sclera shimmer flanking the iris
                p.setBrush(QColor(115, 18, 14, int(190 * eye_fade)))
                p.drawRect(QRectF(cx - rift_hw * 0.58, cy - pix * 1.2 * blink_scale, rift_hw * 1.16, pix * 2.4 * blink_scale))

                # Red-orange pixel iris (stacked crisp pixel rectangles forming a fiery ring)
                p_sz = max(2.0, round(iris_r * 0.28))
                for iy in range(-3, 4):
                    for ix in range(-3, 4):
                        d = math.hypot(ix, iy)
                        if d > 3.25:
                            continue
                        rx = gx + ix * p_sz - p_sz * 0.5
                        ry = gy + iy * p_sz * blink_scale - p_sz * 0.5 * blink_scale
                        if d > 2.25:
                            col_e = QColor(255, 58, 28, int(245 * eye_fade))     # Scarlet-red outer iris
                        elif d > 1.25:
                            col_e = QColor(255, 134, 34, int(250 * eye_fade))    # Fiery red-orange mid iris
                        else:
                            col_e = QColor(255, 194, 58, int(250 * eye_fade))    # Amber-orange inner glow
                        p.setBrush(col_e)
                        p.drawRect(QRectF(rx, ry, p_sz + 0.4, p_sz * blink_scale + 0.4))

                # Sharp dark vertical pixel slit pupil
                p.setBrush(QColor(14, 0, 0, 255))
                p.drawRect(QRectF(gx - p_sz * 0.55, gy - p_sz * 1.85 * blink_scale, p_sz * 1.1, p_sz * 3.7 * blink_scale))

                # Bright specular pixel glint
                p.setBrush(QColor(255, 245, 206, int(245 * eye_fade)))
                p.drawRect(QRectF(gx + p_sz * 0.65, gy - p_sz * 1.55 * blink_scale, p_sz * 0.85, p_sz * 0.85 * blink_scale))
        else:
            # Normal mode: Bold static "KAUL" short name auto-fitted cleanly inside the white inner ring
            from .ui_icons import KAUL_SHORT_NAME, load_kaul_font

            core_label = KAUL_SHORT_NAME
            max_text_w = base_r * 0.90
            pt_sz = max(5.5, base_r * 0.165)
            spacing = 0.6 if dim < 110 else max(1.2, base_r * 0.018)
            font = QFont(load_kaul_font(), 10, QFont.Weight.Bold)
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
            while pt_sz > 4.5:
                font.setPointSizeF(pt_sz)
                if QFontMetricsF(font).horizontalAdvance(core_label) <= max_text_w:
                    break
                pt_sz -= 0.4
            p.setFont(font)
            text_rect = QRectF(cx - base_r * 0.56, cy - base_r * 0.18, base_r * 1.12, base_r * 0.36)
            p.setPen(QColor(10, 132, 255, 135))
            p.drawText(text_rect.translated(0, 1), Qt.AlignmentFlag.AlignCenter, core_label)
            p.setPen(QColor(255, 255, 255, 255))
            p.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, core_label)

        # 9. 360° Surrounding Voice-Waveform Ring (聲紋環繞動畫) ONLY when Voice Chat is active
        voice_active = bool(getattr(self, "_voice_chat_on", False)) and ((self._state in ("LISTENING", "SPEAKING")) or (lvl > 0.02))
        if voice_active:
            eff_lvl = max(0.18 if self._state in ("LISTENING", "SPEAKING") else 0.0, lvl)
            p.save()
            p.translate(cx, cy)

            # Expanding sonic pulse ring
            ripple_t = (self._voice_phase * 0.18) % 1.0
            ripple_r = r * (1.01 + ripple_t * (0.18 + eff_lvl * 0.10))
            ripple_alpha = int((1.0 - ripple_t) * (110 + eff_lvl * 90))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(base_color.red(), base_color.green(), base_color.blue(), ripple_alpha), max(1.0, r * 0.015)))
            p.drawEllipse(QPointF(0.0, 0.0), ripple_r, ripple_r)

            # Continuous 360° harmonic voice ribbon wrapping the outer ring
            pts_n = 72 if dim >= 110 else 44
            wave_path = QPainterPath()
            for i in range(pts_n + 1):
                theta = (i / pts_n) * math.pi * 2.0
                mod = (
                    0.50 * math.sin(theta * 6.0 + self._voice_phase * 2.6)
                    + 0.32 * math.cos(theta * 11.0 - self._voice_phase * 3.4)
                    + 0.18 * math.sin(theta * 17.0 + self._voice_phase * 4.5)
                )
                amp = r * (0.028 + eff_lvl * 0.115) * (0.55 + 0.45 * abs(mod))
                rad = r * 1.02 + amp
                pt = QPointF(math.cos(theta) * rad, math.sin(theta) * rad)
                if i == 0:
                    wave_path.moveTo(pt)
                else:
                    wave_path.lineTo(pt)
            wave_path.closeSubpath()
            # Outer soft glow stroke
            glow_pen = QPen(QColor(base_color.red(), base_color.green(), base_color.blue(), int(75 + eff_lvl * 75)), max(3.0, r * 0.042))
            glow_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(glow_pen)
            p.drawPath(wave_path)
            # Crisp bright inner waveform stroke
            ribbon_pen = QPen(QColor(190, 250, 255, int(190 + eff_lvl * 60)), max(1.3, r * 0.018))
            ribbon_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(ribbon_pen)
            p.drawPath(wave_path)

            # Radial voice-spectrum equalizer ticks around the ring
            spec_n = 44 if dim >= 110 else 28
            for i in range(spec_n):
                ang = (i / spec_n) * math.pi * 2.0 - self._voice_phase * 0.12
                w_val = abs(math.sin(i * 0.85 + self._voice_phase * 2.8) * math.cos(i * 0.4 - self._voice_phase * 1.7))
                bar_h = r * (0.022 + eff_lvl * 0.135 * (0.35 + 0.65 * w_val))
                p.setPen(QPen(QColor(115, 244, 255, int(145 + eff_lvl * 105)), max(1.2, r * 0.016)))
                p.drawLine(
                    QPointF(math.cos(ang) * (r * 0.99), math.sin(ang) * (r * 0.99)),
                    QPointF(math.cos(ang) * (r * 0.99 + bar_h), math.sin(ang) * (r * 0.99 + bar_h)),
                )
            p.restore()

        # Smart Screen Watch amber outer arc
        if self._watching:
            p.save()
            p.translate(cx, cy)
            p.rotate(self._angle * 1.85)
            watch_pen = QPen(QColor(255, 198, 26, int(180 + pulse_val * 65)), max(1.8, r * 0.04))
            watch_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(watch_pen)
            watch_rect = QRectF(-r * 1.07, -r * 1.07, r * 2.14, r * 2.14)
            p.drawArc(watch_rect, 0, 60 * 16)
            p.drawArc(watch_rect, 180 * 16, 60 * 16)
            p.restore()

        # Autonomous Agent Mode emerald halo
        if self._agent_on:
            p.save()
            p.translate(cx, cy)
            p.rotate(-self._angle * 1.15)
            ag_pen = QPen(QColor(0, 245, 160, int(145 + pulse_val * 95)), max(1.6, r * 0.032))
            ag_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(ag_pen)
            ag_rect = QRectF(-r * 1.14, -r * 1.14, r * 2.28, r * 2.28)
            p.drawArc(ag_rect, 90 * 16, 52 * 16)
            p.drawArc(ag_rect, 270 * 16, 52 * 16)
            p.restore()

        if self._show_label and dim >= 110:
            label_text = "AGENT READY" if (self._state == "NOMINAL" and self._agent_on) else self._state
            p.setPen(QColor(base_color.red(), base_color.green(), base_color.blue(), 245))
            lfont = QFont("Segoe UI", max(7, int(dim * 0.045)), QFont.Weight.Bold)
            lfont.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.0)
            p.setFont(lfont)
            p.drawText(QRectF(0, h - 22, w, 20), Qt.AlignmentFlag.AlignCenter, label_text)
