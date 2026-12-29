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
        # Drifting constellation / mind-map star nodes: [x(0..1), y(0..1), vx, vy, radius, color_mix]
        import random as _rnd

        rng = _rnd.Random(42)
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

    def set_agent_mode(self, enabled: bool) -> None:
        self._agent_on = bool(enabled)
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

        # Smoothly ease voice energy so waveform and ring breathing never stutter
        target_lvl = self._mic_level if self._state == "LISTENING" else (0.55 + 0.25 * math.sin(self._pulse * 2.2) if self._state == "SPEAKING" else 0.0)
        self._smooth_lvl += (target_lvl - self._smooth_lvl) * min(1.0, 0.28 * dt_scale)
        if self._smooth_lvl > 0.01 or self._state in ("LISTENING", "SPEAKING"):
            self._voice_phase = (self._voice_phase + (0.18 + self._smooth_lvl * 0.24) * dt_scale) % (math.pi * 20.0)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        dim = min(w, h)
        cx, cy = w / 2.0, h / 2.0
        lvl = max(0.0, self._smooth_lvl)
        t_start = self._agent_start if self._agent_on else self._theme_start
        t_end = self._agent_end if self._agent_on else self._theme_end
        base_color = t_start if self._state == "NOMINAL" else STATE_COLORS.get(self._state, t_start)
        pulse_val = (math.sin(self._pulse) + 1.0) * 0.5
        r = dim * (0.405 + pulse_val * 0.008 + lvl * 0.018)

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
                        alpha = int((1.0 - dist / max_dist) * 115)
                        cr = int(t_start.red() * (1 - m1) + t_end.red() * m1)
                        cg = int(t_start.green() * (1 - m1) + t_end.green() * m1)
                        cb = int(t_start.blue() * (1 - m1) + t_end.blue() * m1)
                        p.setPen(QPen(QColor(cr, cg, cb, alpha), 1.0))
                        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
            p.setPen(Qt.PenStyle.NoPen)
            for idx, (x1, y1, sr, m1) in enumerate(pts):
                cr = int(t_start.red() * (1 - m1) + t_end.red() * m1)
                cg = int(t_start.green() * (1 - m1) + t_end.green() * m1)
                cb = int(t_start.blue() * (1 - m1) + t_end.blue() * m1)
                p.setBrush(QColor(cr, cg, cb, 75))
                if idx % 2 == 0:
                    sq = sr * 2.4
                    p.drawRect(QRectF(x1 - sq / 2.0, y1 - sq / 2.0, sq, sq))
                    p.setBrush(QColor(min(255, cr + 75), min(255, cg + 75), min(255, cb + 75), 235))
                    inner_sq = max(2.0, sr * 1.25)
                    p.drawRect(QRectF(x1 - inner_sq / 2.0, y1 - inner_sq / 2.0, inner_sq, inner_sq))
                else:
                    p.drawEllipse(QPointF(x1, y1), sr * 2.1, sr * 2.1)
                    p.setBrush(QColor(min(255, cr + 65), min(255, cg + 65), min(255, cb + 65), 225))
                    p.drawEllipse(QPointF(x1, y1), sr, sr)

        # 1. Ambient holographic aura (expands when talking/speaking)
        aura_r = r * (1.24 + lvl * 0.14)
        glow = QRadialGradient(QPointF(cx, cy), aura_r)
        glow_col = QColor(base_color)
        glow_col.setAlpha(int(64 + pulse_val * 46 + lvl * 75))
        glow.setColorAt(0.0, glow_col)
        glow.setColorAt(0.58, QColor(base_color.red(), base_color.green(), base_color.blue(), 34))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(glow)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), aura_r, aura_r)

        # 2. Deep teal-obsidian circular housing (matches J.A.R.V.I.S..webp dark core)
        housing = QRadialGradient(QPointF(cx, cy), r)
        housing.setColorAt(0.0, QColor(6, 28, 40, 238))
        housing.setColorAt(0.75, QColor(4, 18, 28, 240))
        housing.setColorAt(1.0, QColor(3, 12, 20, 245))
        p.setBrush(housing)
        p.setPen(QPen(QColor(base_color.red(), base_color.green(), base_color.blue(), 130), max(1.0, r * 0.018)))
        p.drawEllipse(QPointF(cx, cy), r * 0.96, r * 0.96)

        # 3. Outer glowing cyan stabilizer arcs (2 thick asymmetric arcs like J.A.R.V.I.S..webp)
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle * 0.45)
        outer_pen = QPen(QColor(115, 242, 255, int(215 + lvl * 40)), max(2.2, r * 0.048))
        outer_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(outer_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        outer_rect = QRectF(-r * 0.96, -r * 0.96, r * 1.92, r * 1.92)
        p.drawArc(outer_rect, int(18 * 16), int(146 * 16))
        p.drawArc(outer_rect, int(196 * 16), int(142 * 16))
        # Tiny 4 vent dots on left outer rim
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(145, 248, 255, 210))
        for k in range(4):
            a = math.radians(171 + k * 4.5)
            p.drawEllipse(QPointF(math.cos(a) * r * 0.96, math.sin(a) * r * 0.96), max(1.0, r * 0.016), max(1.0, r * 0.016))
        p.restore()

        # 4. Precision radial tick ring (48 crisp cyan ticks)
        p.save()
        p.translate(cx, cy)
        p.rotate(-self._angle * 0.35)
        tick_count = 48 if dim >= 110 else 24
        for i in range(tick_count):
            ang = i * (360.0 / tick_count)
            p.save()
            p.rotate(ang)
            major = i % 4 == 0
            p.setPen(QPen(QColor(base_color.red(), base_color.green(), base_color.blue(), 195 if major else 95), max(1.0, r * (0.018 if major else 0.011))))
            p.drawLine(QPointF(0, -r * 0.83), QPointF(0, -r * (0.91 if major else 0.88)))
            p.restore()
        p.restore()

        # 5. Thick sky-blue segmented energy ring (counter-rotating, matches J.A.R.V.I.S..webp)
        p.save()
        p.translate(cx, cy)
        p.rotate(-self._angle * 1.15)
        seg_pen = QPen(QColor(38, 175, 255, int(165 + pulse_val * 55 + lvl * 35)), max(3.2, r * 0.095))
        seg_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(seg_pen)
        seg_rect = QRectF(-r * 0.75, -r * 0.75, r * 1.50, r * 1.50)
        p.drawArc(seg_rect, int(15 * 16), int(155 * 16))
        p.drawArc(seg_rect, int(195 * 16), int(130 * 16))
        p.restore()

        # 6. Amber/gold accent arc on the left + 4 golden indicator dots along top rim
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle * 0.6)
        amber_pen = QPen(QColor(248, 194, 58, 225), max(1.6, r * 0.028))
        amber_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(amber_pen)
        amb_rect = QRectF(-r * 0.66, -r * 0.66, r * 1.32, r * 1.32)
        p.drawArc(amb_rect, int(145 * 16), int(72 * 16))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 206, 72, 235))
        for k in range(4):
            a = math.radians(-115 + k * 16)
            p.drawEllipse(QPointF(math.cos(a) * r * 0.65, math.sin(a) * r * 0.65), max(1.2, r * 0.022), max(1.2, r * 0.022))
        p.restore()

        # 7. Bright white-cyan inner ring + live voice equalizer bars when talking
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle * 1.5)
        inner_pen = QPen(QColor(215, 250, 255, 235), max(1.5, r * 0.03))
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
                p.setPen(QPen(QColor(135, 248, 255, int(160 + lvl * 90)), max(1.2, r * 0.018)))
                p.drawLine(
                    QPointF(math.cos(ang) * r * 0.60, math.sin(ang) * r * 0.60),
                    QPointF(math.cos(ang) * (r * 0.60 + bar_len), math.sin(ang) * (r * 0.60 + bar_len)),
                )
            p.restore()

        # Static geometric reticle & centered "KAUL" text (never moves or overlaps the white ring)
        base_r = dim * 0.405
        p.setPen(QPen(QColor(72, 188, 232, 55), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), base_r * 0.40, base_r * 0.40)
        p.drawEllipse(QPointF(cx, cy), base_r * 0.25, base_r * 0.25)

        # 8. Bold static "KAUL" short name auto-fitted cleanly inside the white inner ring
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
