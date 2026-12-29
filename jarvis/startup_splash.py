"""K.A.U.L. Pixel Space-Rift Startup Splash Overlay.

Sequence (~3.45s total, click or Esc to skip):
1. Phase 1 (0.00-0.55s): Pixel-art space rift tears open at screen center spraying pixel shards.
2. Phase 2 (0.55-2.35s): Circular K.A.U.L. core emerges smoothly from the rift with 0-100% pixel progress ring,
   full name ("K.A.U.L. — Keeping All Users Lazy"), and orbiting pixel blocks.
3. Phase 3 (2.35-2.80s): At 100%, all pixels are absorbed inward as the core shrinks into a Small Orb.
4. Phase 4 (2.80-3.45s): The Small Orb flies smoothly to the bottom-right corner leaving a pixel-art trail,
   then hands off cleanly to the real FloatingOrbWindow / HUD.
"""

from __future__ import annotations

import math
import random
import time
from typing import Callable, List, Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication, QWidget

from .ui_icons import KAUL_FULL_NAME, KAUL_SHORT_NAME, load_kaul_font


class KaulStartupSplash(QWidget):
    """Full-screen transparent pixel-art space-rift splash animation with 1s start delay and arrival explosion."""

    START_DELAY = 1.00
    RIFT_END = 3.45     # Core + 0-100% + flight end (relative to START_DELAY)
    BURST_SEC = 0.60    # Pixel explosion shrouding bottom-right corner then revealing real Small Orb
    TOTAL_SEC = START_DELAY + RIFT_END + BURST_SEC

    def __init__(
        self,
        on_finished: Optional[Callable[[], None]] = None,
        theme_start: str = "#38bdf8",
        theme_end: str = "#0d47a1",
    ) -> None:
        super().__init__(None)
        self._on_finished = on_finished
        self._done = False
        self._orb_revealed = False
        self._c_light = QColor(theme_start or "#38bdf8")
        self._c_deep = QColor(theme_end or "#0d47a1")
        self._font_fam = load_kaul_font()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.geometry()
            self.setGeometry(geo)
            avail = screen.availableGeometry()
            # Target center of FloatingOrbWindow at bottom-right corner
            self._target_pt = QPointF(avail.right() - 102.0, avail.bottom() - 78.0)
        else:
            self.resize(1280, 720)
            self._target_pt = QPointF(1178.0, 642.0)

        self._center = QPointF(self.width() * 0.5, self.height() * 0.5)
        self._start_ts = time.monotonic()
        self._trail: List[list] = []  # [x, y, size, alpha]

        rng = random.Random(2026)
        # Orbiting & ambient pixel blocks: [angle, base_dist, speed, size, mix]
        self._pixels = [
            [rng.random() * math.pi * 2.0, 148.0 + rng.random() * 96.0, (0.9 + rng.random() * 1.4) * (1 if i % 2 == 0 else -1), rng.choice((6, 8, 10, 12)), rng.random()]
            for i in range(52)
        ]
        # Pixel explosion shards radiating from bottom-right Small Orb corner on arrival
        self._burst = [
            [rng.random() * math.pi * 2.0, 48.0 + rng.random() * 155.0, rng.choice((10, 14, 18, 22)), rng.random()]
            for _ in range(60)
        ]
        # Jagged rift offsets along horizontal crack
        self._rift_pts = [(-1.0 + i * 0.1, (rng.random() - 0.5) * 20.0) for i in range(21)]

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._start_ts = time.monotonic()
        self.show()
        self.raise_()
        self._timer.start()

    def _trigger_reveal(self) -> None:
        if self._orb_revealed:
            return
        self._orb_revealed = True
        # Ensure explosion stays on top while the real Small Orb appears underneath it
        if self._on_finished is not None:
            try:
                self._on_finished()
            except Exception:
                pass
        self.raise_()

    def _finish(self) -> None:
        if self._done:
            return
        self._done = True
        self._timer.stop()
        self._trigger_reveal()
        self.close()

    def mousePressEvent(self, _event) -> None:
        self._finish()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._finish()

    def _mix_color(self, mix: float, alpha: int = 255) -> QColor:
        r = int(self._c_light.red() * (1 - mix) + self._c_deep.red() * mix)
        g = int(self._c_light.green() * (1 - mix) + self._c_deep.green() * mix)
        b = int(self._c_light.blue() * (1 - mix) + self._c_deep.blue() * mix)
        return QColor(r, g, b, max(0, min(255, alpha)))

    def _tick(self) -> None:
        raw_elapsed = time.monotonic() - self._start_ts
        if raw_elapsed >= self.TOTAL_SEC:
            self._finish()
            return

        elapsed = raw_elapsed - self.START_DELAY
        # Reveal real Small Orb underneath the pixel explosion cover right after impact
        if elapsed >= self.RIFT_END + 0.14:
            self._trigger_reveal()

        # Fade existing flight trail pixels
        next_trail: List[list] = []
        for tr in self._trail:
            tr[3] -= 13
            if tr[3] > 8:
                next_trail.append(tr)
        self._trail = next_trail

        # During Phase 4 (flight), spawn bigger denser pixel trail squares
        if 2.80 <= elapsed < self.RIFT_END:
            t_fly = min(1.0, (elapsed - 2.80) / 0.65)
            ease = 1.0 - (1.0 - t_fly) ** 3
            cx = self._center.x() + (self._target_pt.x() - self._center.x()) * ease
            cy = self._center.y() + (self._target_pt.y() - self._center.y()) * ease - math.sin(t_fly * math.pi) * 65.0
            for _ in range(5):
                ox = random.uniform(-16, 16)
                oy = random.uniform(-16, 16)
                self._trail.append([round((cx + ox) / 4) * 4, round((cy + oy) / 4) * 4, random.choice((9, 12, 15, 18)), 245])

        self.update()

    def paintEvent(self, _event) -> None:
        raw_elapsed = time.monotonic() - self._start_ts
        elapsed = raw_elapsed - self.START_DELAY
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        cx, cy = self._center.x(), self._center.y()

        # Pre-start 1.0s pause: gentle atmospheric veil + pulsing center pixel seed so user sees the full opening
        if elapsed < 0.0:
            prep = min(1.0, raw_elapsed / max(0.01, self.START_DELAY))
            p.fillRect(QRectF(0, 0, w, h), QColor(2, 6, 14, int(115 + 70 * prep)))
            pulse = 0.7 + 0.3 * math.sin(raw_elapsed * 10.0)
            sz = 10.0 + 6.0 * prep * pulse
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self._mix_color(0.15, int(175 * prep)))
            p.drawRect(QRectF(cx - sz, cy - sz, sz * 2, sz * 2))
            p.setBrush(QColor(245, 252, 255, int(235 * prep)))
            p.drawRect(QRectF(cx - sz * 0.45, cy - sz * 0.45, sz * 0.9, sz * 0.9))
            return

        # Subtle dark veil during rift & loading, fading out during flight
        if elapsed < 2.80:
            veil_a = 185
        elif elapsed < self.RIFT_END:
            t_fly = min(1.0, (elapsed - 2.80) / 0.65)
            veil_a = int((1.0 - t_fly) * 165)
        else:
            veil_a = 0
        if veil_a > 2:
            p.fillRect(QRectF(0, 0, w, h), QColor(2, 6, 14, veil_a))

        # PHASE 1: Pixel-art Space Rift tearing open (0.00 - 0.90s after delay)
        if elapsed < 0.90:
            open_t = min(1.0, elapsed / 0.52)
            fade_t = 1.0 if elapsed < 0.58 else max(0.0, 1.0 - (elapsed - 0.58) / 0.32)
            rift_half_w = (260.0 + open_t * 180.0) * open_t
            rift_half_h = (82.0 * open_t) * fade_t
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(len(self._rift_pts)):
                nx, jy = self._rift_pts[i]
                px = round((cx + nx * rift_half_w) / 6) * 6
                py = round((cy + jy) / 6) * 6
                blk_h = max(8.0, round((rift_half_h * (1.0 - abs(nx) * 0.72)) / 6) * 6)
                p.setBrush(self._mix_color(abs(nx), int(175 * fade_t)))
                p.drawRect(QRectF(px - 7, py - blk_h, 14, blk_h * 2))
                p.setBrush(QColor(240, 250, 255, int(245 * fade_t)))
                p.drawRect(QRectF(px - 5, py - 5, 10, 10))

        # Draw pixel-art flight trail behind Small Orb in Phase 4
        if self._trail:
            p.setPen(Qt.PenStyle.NoPen)
            for tx, ty, ts, ta in self._trail:
                p.setBrush(self._mix_color(0.25, int(ta)))
                p.drawRect(QRectF(tx - ts / 2, ty - ts / 2, ts, ts))
                p.setBrush(QColor(255, 255, 255, int(ta * 0.72)))
                p.drawRect(QRectF(tx - ts / 4, ty - ts / 4, ts / 2, ts / 2))

        # PHASE 5: Arrival pixel explosion covering bottom-right corner, revealing real Small Orb
        if elapsed >= self.RIFT_END:
            bt = min(1.0, (elapsed - self.RIFT_END) / self.BURST_SEC)
            tx, ty = self._target_pt.x(), self._target_pt.y()
            # Bright covering flash at impact that quickly clears to reveal real Small Orb
            if bt < 0.45:
                flash_a = int((1.0 - bt / 0.45) * 235)
                r_flash = 58.0 + bt * 120.0
                fg = QRadialGradient(QPointF(tx, ty), r_flash)
                fg.setColorAt(0.0, QColor(245, 252, 255, flash_a))
                fg.setColorAt(0.5, self._mix_color(0.2, int(flash_a * 0.85)))
                fg.setColorAt(1.0, QColor(0, 0, 0, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fg)
                p.drawEllipse(QPointF(tx, ty), r_flash, r_flash)

            p.setPen(Qt.PenStyle.NoPen)
            ease_b = 1.0 - (1.0 - bt) ** 2.6
            alpha_b = int(250 * (1.0 - bt ** 1.6))
            for ang, max_d, sz, mix in self._burst:
                d = max_d * ease_b
                bx = round((tx + math.cos(ang) * d) / 4) * 4
                by = round((ty + math.sin(ang) * d) / 4) * 4
                cur_sz = max(4.0, sz * (1.0 - bt * 0.48))
                p.setBrush(self._mix_color(mix, alpha_b))
                p.drawRect(QRectF(bx - cur_sz / 2, by - cur_sz / 2, cur_sz, cur_sz))
                p.setBrush(QColor(255, 255, 255, int(alpha_b * 0.72)))
                p.drawRect(QRectF(bx - cur_sz / 4, by - cur_sz / 4, cur_sz / 2, cur_sz / 2))
            return

        # Compute core position, scale, and progress across Phases 2-4
        if elapsed < 0.35:
            return
        if elapsed < 2.35:
            # Phase 2: smooth emergence & 0-100% loading
            emerge = min(1.0, (elapsed - 0.35) / 0.35)
            scale = 0.2 + 0.8 * (1.0 - (1.0 - emerge) ** 3)
            pct = int(min(100, max(0, ((elapsed - 0.55) / 1.75) * 100)))
            absorb = 0.0
            cur_x, cur_y = cx, cy
            orb_mode = False
        elif elapsed < 2.80:
            # Phase 3: pixel absorption & shrink to Small Orb
            absorb = min(1.0, (elapsed - 2.35) / 0.45)
            ease = absorb ** 2
            scale = 1.0 - ease * 0.68
            pct = 100
            cur_x, cur_y = cx, cy
            orb_mode = absorb > 0.65
        else:
            # Phase 4: flight to bottom-right Small Orb position
            t_fly = min(1.0, (elapsed - 2.80) / 0.65)
            ease = 1.0 - (1.0 - t_fly) ** 3
            scale = 0.32
            pct = 100
            absorb = 1.0
            cur_x = cx + (self._target_pt.x() - cx) * ease
            cur_y = cy + (self._target_pt.y() - cy) * ease - math.sin(t_fly * math.pi) * 65.0
            orb_mode = True

        # Orbiting / absorbed pixel blocks around core
        if absorb < 0.99:
            p.setPen(Qt.PenStyle.NoPen)
            for ang0, bdist, spd, sz, mix in self._pixels:
                ang = ang0 + elapsed * spd
                dist = bdist * (1.0 - absorb * 0.92) * scale
                px = round((cur_x + math.cos(ang) * dist) / 4) * 4
                py = round((cur_y + math.sin(ang) * dist) / 4) * 4
                col = self._mix_color(mix, int(235 * (1.0 - absorb * 0.4)))
                p.setBrush(col)
                p.drawRect(QRectF(px - sz / 2, py - sz / 2, sz, sz))
                p.setBrush(QColor(255, 255, 255, int(190 * (1.0 - absorb * 0.5))))
                p.drawRect(QRectF(px - sz / 4, py - sz / 4, sz / 2, sz / 2))

        core_r = 122.0 * scale

        # Soft ambient glow behind circular core
        aura = QRadialGradient(QPointF(cur_x, cur_y), core_r * 1.45)
        aura.setColorAt(0.0, self._mix_color(0.1, 130))
        aura.setColorAt(0.6, self._mix_color(0.8, 55))
        aura.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(aura)
        p.drawEllipse(QPointF(cur_x, cur_y), core_r * 1.45, core_r * 1.45)

        # Shadowed dark glass circular core
        bg = QRadialGradient(QPointF(cur_x, cur_y), core_r)
        bg.setColorAt(0.0, QColor(12, 26, 48, 245))
        bg.setColorAt(1.0, QColor(4, 10, 22, 250))
        p.setBrush(bg)
        p.setPen(QPen(self._c_light, max(2.0, 3.0 * scale)))
        p.drawEllipse(QPointF(cur_x, cur_y), core_r, core_r)

        if orb_mode:
            # Tiny crisp KAUL orb center flash while flying to corner
            p.setPen(QColor(255, 255, 255, 255))
            p.setFont(QFont(self._font_fam, max(7, int(18 * scale)), QFont.Weight.Bold))
            p.drawText(QRectF(cur_x - core_r, cur_y - core_r, core_r * 2, core_r * 2), Qt.AlignmentFlag.AlignCenter, KAUL_SHORT_NAME)
            return

        # Pixel-segmented 0-100% circular loading ring
        segs = 32
        filled = int((pct / 100.0) * segs)
        ring_r = core_r * 0.84
        for i in range(segs):
            a = -math.pi / 2.0 + (i / segs) * math.pi * 2.0
            sx = round((cur_x + math.cos(a) * ring_r) / 2) * 2
            sy = round((cur_y + math.sin(a) * ring_r) / 2) * 2
            blk = max(4.0, 8.0 * scale)
            if i < filled:
                p.setBrush(self._mix_color(i / max(1, segs - 1), 255))
            else:
                p.setBrush(QColor(255, 255, 255, 38))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRect(QRectF(sx - blk / 2, sy - blk / 2, blk, blk))

        # Center KAUL short name + 0-100% pixel counter + full name
        p.setPen(QColor(255, 255, 255, 255))
        p.setFont(QFont(self._font_fam, max(8, int(28 * scale)), QFont.Weight.Bold))
        p.drawText(QRectF(cur_x - core_r, cur_y - 34 * scale, core_r * 2, 38 * scale), Qt.AlignmentFlag.AlignCenter, KAUL_SHORT_NAME)

        p.setPen(self._c_light)
        p.setFont(QFont("Consolas", max(8, int(15 * scale)), QFont.Weight.Bold))
        p.drawText(QRectF(cur_x - core_r, cur_y + 6 * scale, core_r * 2, 24 * scale), Qt.AlignmentFlag.AlignCenter, f"{pct:02d}%")

        # Full name pill right beneath the circular core
        if scale > 0.65:
            p.setPen(QColor(240, 248, 255, int(235 * (1.0 - absorb))))
            p.setFont(QFont(self._font_fam, max(8, int(12 * scale)), QFont.Weight.DemiBold))
            p.drawText(
                QRectF(cur_x - 240, cur_y + core_r + 16, 480, 28),
                Qt.AlignmentFlag.AlignCenter,
                KAUL_FULL_NAME,
            )


class KaulShutdownSplash(QWidget):
    """Pixel-art space-rift closing animation (~1.45s) played when quitting K.A.U.L."""

    TOTAL_SEC = 1.45

    def __init__(
        self,
        on_finished: Optional[Callable[[], None]] = None,
        theme_start: str = "#38bdf8",
        theme_end: str = "#0d47a1",
    ) -> None:
        super().__init__(None)
        self._on_finished = on_finished
        self._done = False
        self._c_light = QColor(theme_start or "#38bdf8")
        self._c_deep = QColor(theme_end or "#0d47a1")
        self._font_fam = load_kaul_font()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        screen = QApplication.primaryScreen()
        if screen is not None:
            self.setGeometry(screen.geometry())
        else:
            self.resize(1280, 720)

        self._center = QPointF(self.width() * 0.5, self.height() * 0.5)
        self._start_ts = time.monotonic()

        rng = random.Random(9001)
        # Pixel shards bursting then sucked into the closing rift: [angle, max_dist, size, mix]
        self._shards = [
            [rng.random() * math.pi * 2.0, 90.0 + rng.random() * 190.0, rng.choice((6, 8, 10, 12)), rng.random()]
            for _ in range(36)
        ]
        self._rift_pts = [(-1.0 + i * 0.1, (rng.random() - 0.5) * 16.0) for i in range(21)]

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._start_ts = time.monotonic()
        self.show()
        self.raise_()
        self._timer.start()

    def _finish(self) -> None:
        if self._done:
            return
        self._done = True
        self._timer.stop()
        self.close()
        if self._on_finished is not None:
            try:
                self._on_finished()
            except Exception:
                pass

    def _mix_color(self, mix: float, alpha: int = 255) -> QColor:
        r = int(self._c_light.red() * (1 - mix) + self._c_deep.red() * mix)
        g = int(self._c_light.green() * (1 - mix) + self._c_deep.green() * mix)
        b = int(self._c_light.blue() * (1 - mix) + self._c_deep.blue() * mix)
        return QColor(r, g, b, max(0, min(255, alpha)))

    def _tick(self) -> None:
        if (time.monotonic() - self._start_ts) >= self.TOTAL_SEC:
            self._finish()
            return
        self.update()

    def paintEvent(self, _event) -> None:
        t = min(1.0, (time.monotonic() - self._start_ts) / self.TOTAL_SEC)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        cx, cy = self._center.x(), self._center.y()

        # Dark fading veil
        veil_a = int(math.sin(t * math.pi) * 175)
        if veil_a > 2:
            p.fillRect(QRectF(0, 0, w, h), QColor(2, 6, 14, veil_a))

        # Core shrinks into the closing pixel rift
        if t < 0.55:
            p_core = t / 0.55
            scale = 1.0 - (p_core ** 2) * 0.85
            core_r = 96.0 * scale
            aura = QRadialGradient(QPointF(cx, cy), core_r * 1.4)
            aura.setColorAt(0.0, self._mix_color(0.1, int(145 * (1.0 - p_core * 0.5))))
            aura.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(aura)
            p.drawEllipse(QPointF(cx, cy), core_r * 1.4, core_r * 1.4)

            p.setBrush(QColor(8, 16, 30, int(240 * (1.0 - p_core * 0.4))))
            p.setPen(QPen(self._c_light, max(1.5, 2.5 * scale)))
            p.drawEllipse(QPointF(cx, cy), core_r, core_r)

            if scale > 0.35:
                p.setPen(QColor(255, 255, 255, int(255 * (1.0 - p_core))))
                p.setFont(QFont(self._font_fam, max(7, int(22 * scale)), QFont.Weight.Bold))
                p.drawText(QRectF(cx - core_r, cy - core_r, core_r * 2, core_r * 2), Qt.AlignmentFlag.AlignCenter, KAUL_SHORT_NAME)

        # Outward burst then inward collapse of pixel shards
        p.setPen(Qt.PenStyle.NoPen)
        shard_env = math.sin(t * math.pi)
        for ang, max_d, sz, mix in self._shards:
            d = max_d * shard_env
            px = round((cx + math.cos(ang + t * 1.4) * d) / 4) * 4
            py = round((cy + math.sin(ang + t * 1.4) * d) / 4) * 4
            p.setBrush(self._mix_color(mix, int(235 * (1.0 - t * 0.85))))
            p.drawRect(QRectF(px - sz / 2, py - sz / 2, sz, sz))
            p.setBrush(QColor(255, 255, 255, int(190 * (1.0 - t))))
            p.drawRect(QRectF(px - sz / 4, py - sz / 4, sz / 2, sz / 2))

        # Horizontal pixel space rift seals shut during second half
        rift_env = math.sin(max(0.0, (t - 0.15) / 0.85) * math.pi)
        if rift_env > 0.02:
            half_w = 280.0 * rift_env
            half_h = 34.0 * rift_env
            for nx, jy in self._rift_pts:
                px = round((cx + nx * half_w) / 6) * 6
                py = round((cy + jy * rift_env) / 6) * 6
                blk_h = max(4.0, round((half_h * (1.0 - abs(nx) * 0.72)) / 6) * 6)
                p.setBrush(self._mix_color(abs(nx), int(185 * rift_env)))
                p.drawRect(QRectF(px - 6, py - blk_h, 12, blk_h * 2))
                p.setBrush(QColor(245, 252, 255, int(240 * rift_env)))
                p.drawRect(QRectF(px - 4, py - 3, 8, 6))


class KaulCollapseToOrbSplash(QWidget):
    """Big HUD window dissolves into glowing pixel blocks sucked straight into the Small Orb."""

    TOTAL_SEC = 0.62

    def __init__(
        self,
        source_rect: QRectF,
        target_pt: QPointF,
        on_finished: Optional[Callable[[], None]] = None,
        theme_start: str = "#38bdf8",
        theme_end: str = "#0d47a1",
    ) -> None:
        super().__init__(None)
        self._on_finished = on_finished
        self._done = False
        self._c_light = QColor(theme_start or "#38bdf8")
        self._c_deep = QColor(theme_end or "#0d47a1")
        self._target = target_pt

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        screen = QApplication.primaryScreen()
        geo = screen.virtualGeometry() if screen is not None else source_rect.toRect()
        self.setGeometry(geo)
        ox, oy = float(geo.x()), float(geo.y())
        self._tx = target_pt.x() - ox
        self._ty = target_pt.y() - oy

        # Build a crisp grid of pixel blocks across the HUD region
        rng = random.Random(7331)
        cols, rows = 14, 9
        self._blocks: List[list] = []
        for r in range(rows):
            for c in range(cols):
                fx = (c + 0.5) / cols
                fy = (r + 0.5) / rows
                sx = (source_rect.x() - ox) + fx * source_rect.width()
                sy = (source_rect.y() - oy) + fy * source_rect.height()
                delay = rng.uniform(0.0, 0.24)
                sz = rng.choice((10.0, 14.0, 18.0))
                mix = (fx + fy) * 0.5
                self._blocks.append([sx, sy, sz, delay, mix, rng.uniform(-35, 35)])

        self._start_ts = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._start_ts = time.monotonic()
        self.show()
        self.raise_()
        self._timer.start()

    def _finish(self) -> None:
        if self._done:
            return
        self._done = True
        self._timer.stop()
        self.close()
        if self._on_finished is not None:
            try:
                self._on_finished()
            except Exception:
                pass

    def _tick(self) -> None:
        if (time.monotonic() - self._start_ts) >= self.TOTAL_SEC:
            self._finish()
            return
        self.update()

    def paintEvent(self, _event) -> None:
        elapsed = time.monotonic() - self._start_ts
        p = QPainter(self)
        p.setPen(Qt.PenStyle.NoPen)
        for sx, sy, sz, delay, mix, arc in self._blocks:
            lt = max(0.0, min(1.0, (elapsed - delay) / (self.TOTAL_SEC - 0.22)))
            ease = lt ** 2.2
            x = sx + (self._tx - sx) * ease
            y = sy + (self._ty - sy) * ease - math.sin(lt * math.pi) * arc
            cur_sz = max(3.0, sz * (1.0 - ease * 0.65))
            alpha = int(235 * (1.0 - ease * 0.7))
            cr = int(self._c_light.red() * (1 - mix) + self._c_deep.red() * mix)
            cg = int(self._c_light.green() * (1 - mix) + self._c_deep.green() * mix)
            cb = int(self._c_light.blue() * (1 - mix) + self._c_deep.blue() * mix)
            p.setBrush(QColor(cr, cg, cb, alpha))
            p.drawRect(QRectF(x - cur_sz / 2, y - cur_sz / 2, cur_sz, cur_sz))
            p.setBrush(QColor(245, 252, 255, int(alpha * 0.6)))
            p.drawRect(QRectF(x - cur_sz / 4, y - cur_sz / 4, cur_sz / 2, cur_sz / 2))


class KaulPixelAssembleSplash(QWidget):
    """3-stage window opening animation: button spits pixels -> converge to center -> large space rift -> full-window pixel trace."""

    TOTAL_SEC = 1.25

    def __init__(
        self,
        origin_pt: QPointF,
        target_rect: QRectF,
        theme_start: str = "#38bdf8",
        theme_end: str = "#0d47a1",
        on_reveal: Optional[Callable[[], None]] = None,
        reveal_at: float = 0.62,
        on_finished: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(None)
        self._c_light = QColor(theme_start or "#38bdf8")
        self._c_deep = QColor(theme_end or "#0d47a1")
        self._on_reveal = on_reveal
        self._reveal_at = max(0.0, min(self.TOTAL_SEC, float(reveal_at)))
        self._on_finished = on_finished
        self._revealed = False
        self._done = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        screen = QApplication.primaryScreen()
        geo = screen.virtualGeometry() if screen is not None else target_rect.toRect()
        self.setGeometry(geo)
        ox, oy = float(geo.x()), float(geo.y())
        sx = origin_pt.x() - ox
        sy = origin_pt.y() - oy
        tr = QRectF(target_rect.x() - ox, target_rect.y() - oy, target_rect.width(), target_rect.height())
        self._target_rect = tr
        self._cx = tr.center().x()
        self._cy = tr.center().y()

        rng = random.Random(4242)
        # Stage 1: particles spat out from button converging to target center
        self._in_particles: List[list] = []
        for _ in range(72):
            ang = rng.random() * math.pi * 2.0
            burst_r = 32.0 + rng.random() * 96.0
            self._in_particles.append([
                sx,
                sy,
                sx + math.cos(ang) * burst_r,
                sy + math.sin(ang) * burst_r,
                rng.choice((7.0, 9.0, 12.0, 15.0)),
                rng.random(),
                rng.uniform(0.0, 0.08),
            ])

        # Stage 2: jagged offsets for large full-width space rift
        self._rift_pts = [(-1.0 + i * 0.08, (rng.random() - 0.5) * 30.0) for i in range(26)]

        # Stage 3a: dense perimeter tracing particles reaching the full window border + slight overshoot
        self._trace_particles: List[list] = []
        pad = 14.0
        for i in range(120):
            frac = i / 120.0
            edge = i % 4
            if edge == 0:
                tx = tr.left() - pad + rng.random() * (tr.width() + pad * 2)
                ty = tr.top() - rng.uniform(0.0, pad)
            elif edge == 1:
                tx = tr.left() - pad + rng.random() * (tr.width() + pad * 2)
                ty = tr.bottom() + rng.uniform(0.0, pad)
            elif edge == 2:
                tx = tr.left() - rng.uniform(0.0, pad)
                ty = tr.top() - pad + rng.random() * (tr.height() + pad * 2)
            else:
                tx = tr.right() + rng.uniform(0.0, pad)
                ty = tr.top() - pad + rng.random() * (tr.height() + pad * 2)
            self._trace_particles.append([tx, ty, rng.choice((8.0, 10.0, 13.0, 16.0)), rng.random(), frac * 0.14])

        # Stage 3b: interior pixel sweep covering the entire window body so particles span the whole rect
        self._fill_particles: List[list] = []
        for i in range(64):
            tx = tr.left() + rng.random() * tr.width()
            ty = tr.top() + rng.random() * tr.height()
            self._fill_particles.append([tx, ty, rng.choice((7.0, 9.0, 12.0, 15.0)), rng.random(), rng.uniform(0.0, 0.18)])

        self._start_ts = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def _mix_color(self, mix: float, alpha: int = 255) -> QColor:
        r = int(self._c_light.red() * (1 - mix) + self._c_deep.red() * mix)
        g = int(self._c_light.green() * (1 - mix) + self._c_deep.green() * mix)
        b = int(self._c_light.blue() * (1 - mix) + self._c_deep.blue() * mix)
        return QColor(r, g, b, max(0, min(255, alpha)))

    def _trigger_reveal(self) -> None:
        if self._revealed:
            return
        self._revealed = True
        if self._on_reveal is not None:
            try:
                self._on_reveal()
            except Exception:
                pass
        self.raise_()

    def _finish(self) -> None:
        if self._done:
            return
        self._done = True
        self._timer.stop()
        self._trigger_reveal()
        self.close()
        if self._on_finished is not None:
            try:
                self._on_finished()
            except Exception:
                pass

    def start(self) -> None:
        self._start_ts = time.monotonic()
        self.show()
        self.raise_()
        self._timer.start()

    def _tick(self) -> None:
        elapsed = time.monotonic() - self._start_ts
        if not self._revealed and elapsed >= self._reveal_at:
            self._trigger_reveal()
        if elapsed >= self.TOTAL_SEC:
            self._finish()
            return
        self.update()

    def paintEvent(self, _event) -> None:
        elapsed = time.monotonic() - self._start_ts
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx, cy = self._cx, self._cy
        tr = self._target_rect

        # Stage 1 (0.00 - 0.40s): button spits out pixel particles -> converge to center
        if elapsed < 0.40:
            p.setPen(Qt.PenStyle.NoPen)
            for sx, sy, bx, by, sz, mix, delay in self._in_particles:
                lt = max(0.0, min(1.0, (elapsed - delay) / 0.32))
                if lt < 0.35:
                    sub = 1.0 - (1.0 - lt / 0.35) ** 2
                    x = sx + (bx - sx) * sub
                    y = sy + (by - sy) * sub
                else:
                    sub = ((lt - 0.35) / 0.65) ** 2.2
                    x = bx + (cx - bx) * sub
                    y = by + (cy - by) * sub
                alpha = int(245 * (1.0 - max(0.0, lt - 0.78) / 0.22))
                p.setBrush(self._mix_color(mix, alpha))
                p.drawRect(QRectF(x - sz / 2, y - sz / 2, sz, sz))
                p.setBrush(QColor(245, 252, 255, int(alpha * 0.72)))
                p.drawRect(QRectF(x - sz / 4, y - sz / 4, sz / 2, sz / 2))

        # Stage 2 (0.28 - 0.90s): large pixel space rift tearing wider than the target window
        if 0.28 <= elapsed < 0.92:
            rt = (elapsed - 0.28) / 0.64
            open_t = min(1.0, rt / 0.38)
            fade_t = 1.0 if rt < 0.56 else max(0.0, 1.0 - (rt - 0.56) / 0.44)
            rift_half_w = max(200.0, tr.width() * 0.62) * open_t
            rift_half_h = max(64.0, tr.height() * 0.28) * open_t * fade_t
            p.setPen(Qt.PenStyle.NoPen)
            for nx, jy in self._rift_pts:
                px = round((cx + nx * rift_half_w) / 6) * 6
                py = round((cy + jy) / 6) * 6
                blk_h = max(6.0, round((rift_half_h * (1.0 - abs(nx) * 0.65)) / 6) * 6)
                p.setBrush(self._mix_color(abs(nx), int(195 * fade_t)))
                p.drawRect(QRectF(px - 8, py - blk_h, 16, blk_h * 2))
                p.setBrush(QColor(245, 252, 255, int(245 * fade_t)))
                p.drawRect(QRectF(px - 5, py - 5, 10, 10))

        # Stage 3 (0.44 - 1.25s): particles sweep across the entire window + trace full outer frame
        if elapsed >= 0.44:
            st = min(1.0, (elapsed - 0.44) / 0.81)
            p.setPen(Qt.PenStyle.NoPen)
            for tx, ty, sz, mix, delay in self._fill_particles:
                lt = max(0.0, min(1.0, (st - delay) / max(0.2, 0.72 - delay)))
                ease = 1.0 - (1.0 - lt) ** 2.6
                x = cx + (tx - cx) * ease
                y = cy + (ty - cy) * ease
                alpha = int(215 * (1.0 - max(0.0, st - 0.50) / 0.50))
                p.setBrush(self._mix_color(mix, alpha))
                p.drawRect(QRectF(x - sz / 2, y - sz / 2, sz, sz))
            for tx, ty, sz, mix, delay in self._trace_particles:
                lt = max(0.0, min(1.0, (st - delay) / max(0.2, 0.78 - delay)))
                ease = 1.0 - (1.0 - lt) ** 3
                x = cx + (tx - cx) * ease
                y = cy + (ty - cy) * ease
                alpha = int(248 * (1.0 - max(0.0, st - 0.68) / 0.32))
                p.setBrush(self._mix_color(mix, alpha))
                p.drawRect(QRectF(x - sz / 2, y - sz / 2, sz, sz))
                p.setBrush(QColor(245, 252, 255, int(alpha * 0.72)))
                p.drawRect(QRectF(x - sz / 4, y - sz / 4, sz / 2, sz / 2))

            # Progressive glowing pixel outline expanding from center to full window frame
            grow = min(1.0, st / 0.62)
            ease_g = 1.0 - (1.0 - grow) ** 3
            gw = tr.width() * ease_g
            gh = tr.height() * ease_g
            frame_rect = QRectF(cx - gw * 0.5, cy - gh * 0.5, gw, gh)
            border_a = int(255 * (1.0 - max(0.0, st - 0.65) / 0.35))
            p.setBrush(QColor(self._c_deep.red(), self._c_deep.green(), self._c_deep.blue(), int(border_a * 0.24)))
            p.setPen(QPen(QColor(self._c_light.red(), self._c_light.green(), self._c_light.blue(), border_a), 2.5))
            p.drawRoundedRect(frame_rect, 14.0, 14.0)


class KaulModeTransitionSplash(QWidget):
    """Sleek bottom-to-top glowing horizontal scanline sweep for mode switches."""

    TOTAL_SEC = 0.62

    def __init__(
        self,
        target_mode: str = "agent",
        prev_mode: str = "normal",
        on_midpoint: Optional[Callable[[], None]] = None,
        on_finished: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(None)
        self._target_mode = (target_mode or "normal").lower()
        self._prev_mode = (prev_mode or "normal").lower()
        self._on_midpoint = on_midpoint
        self._on_finished = on_finished
        self._midpoint_done = False
        self._done = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        screen = QApplication.primaryScreen()
        geo = screen.geometry() if screen is not None else QRectF(0, 0, 1280, 720).toRect()
        self.setGeometry(geo)

        if self._target_mode == "agent":
            self._c_light, self._c_deep = QColor("#ff6b6b"), QColor("#8e0000")
        elif self._target_mode == "code":
            self._c_light, self._c_deep = QColor("#4ade80"), QColor("#065f46")
        else:
            self._c_light, self._c_deep = QColor("#38bdf8"), QColor("#0d47a1")

        rng = random.Random(int(time.monotonic() * 1000) & 0xFFFF)
        self._sparks: List[list] = [
            [rng.random(), rng.uniform(-18.0, 22.0), rng.choice((2.5, 3.5, 4.5, 6.0)), rng.uniform(0.55, 1.0)]
            for _ in range(28)
        ]

        self._start_ts = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._start_ts = time.monotonic()
        self.show()
        self.raise_()
        self._timer.start()

    def _fire_midpoint(self) -> None:
        if self._midpoint_done:
            return
        self._midpoint_done = True
        if self._on_midpoint is not None:
            try:
                self._on_midpoint()
            except Exception:
                pass
        self.raise_()

    def _tick(self) -> None:
        elapsed = time.monotonic() - self._start_ts
        if elapsed >= self.TOTAL_SEC * 0.44:
            self._fire_midpoint()
        if elapsed >= self.TOTAL_SEC:
            self._timer.stop()
            self._fire_midpoint()
            self.close()
            if not self._done:
                self._done = True
                if self._on_finished is not None:
                    try:
                        self._on_finished()
                    except Exception:
                        pass
            return
        self.update()

    def paintEvent(self, _event) -> None:
        t = min(1.0, (time.monotonic() - self._start_ts) / self.TOTAL_SEC)
        ease = 1.0 - (1.0 - t) ** 2.1
        w, h = float(self.width()), float(self.height())
        scan_y = h * (1.0 - ease)
        env = math.sin(min(1.0, t) * math.pi)
        alpha_main = int(255 * max(0.0, min(1.0, env * 1.18)))

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)

        # Soft trailing tint band directly beneath the sweeping line
        trail_h = min(160.0, h * 0.22)
        grad = QLinearGradient(QPointF(0.0, scan_y), QPointF(0.0, scan_y + trail_h))
        grad.setColorAt(0.0, QColor(self._c_light.red(), self._c_light.green(), self._c_light.blue(), int(alpha_main * 0.42)))
        grad.setColorAt(0.32, QColor(self._c_deep.red(), self._c_deep.green(), self._c_deep.blue(), int(alpha_main * 0.20)))
        grad.setColorAt(1.0, QColor(self._c_deep.red(), self._c_deep.green(), self._c_deep.blue(), 0))
        p.fillRect(QRectF(0.0, scan_y, w, trail_h), grad)

        # Subtle upper pre-glow ahead of the line
        pre_h = 34.0
        pre_grad = QLinearGradient(QPointF(0.0, scan_y - pre_h), QPointF(0.0, scan_y))
        pre_grad.setColorAt(0.0, QColor(self._c_light.red(), self._c_light.green(), self._c_light.blue(), 0))
        pre_grad.setColorAt(1.0, QColor(self._c_light.red(), self._c_light.green(), self._c_light.blue(), int(alpha_main * 0.26)))
        p.fillRect(QRectF(0.0, scan_y - pre_h, w, pre_h), pre_grad)

        # Crisp glowing horizontal beam line
        p.setBrush(QColor(self._c_light.red(), self._c_light.green(), self._c_light.blue(), int(alpha_main * 0.85)))
        p.drawRect(QRectF(0.0, scan_y - 4.0, w, 8.0))
        p.setBrush(QColor(255, 255, 255, int(alpha_main * 0.96)))
        p.drawRect(QRectF(0.0, scan_y - 1.5, w, 3.0))

        # Delicate pixel sparks riding the scanline
        for fx, oy, sz, strength in self._sparks:
            sx = fx * w
            sy = scan_y + oy * (0.6 + 0.6 * t)
            sa = int(alpha_main * strength * 0.85)
            p.setBrush(QColor(self._c_light.red(), self._c_light.green(), self._c_light.blue(), sa))
            p.drawRect(QRectF(sx - sz * 0.5, sy - sz * 0.5, sz, sz))
            p.setBrush(QColor(255, 255, 255, int(sa * 0.72)))
            p.drawRect(QRectF(sx - sz * 0.22, sy - sz * 0.22, sz * 0.44, sz * 0.44))




