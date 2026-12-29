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
    """Full-screen transparent pixel-art space-rift splash animation."""

    TOTAL_SEC = 3.45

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
            [rng.random() * math.pi * 2.0, 148.0 + rng.random() * 88.0, (0.9 + rng.random() * 1.4) * (1 if i % 2 == 0 else -1), rng.choice((4, 6, 8, 10)), rng.random()]
            for i in range(42)
        ]
        # Jagged rift offsets along horizontal crack
        self._rift_pts = [(-1.0 + i * 0.1, (rng.random() - 0.5) * 18.0) for i in range(21)]

        self._timer = QTimer(self)
        self._timer.setInterval(22)  # ~45 FPS smooth animation for 3.4s splash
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
        elapsed = time.monotonic() - self._start_ts
        if elapsed >= self.TOTAL_SEC:
            self._finish()
            return

        # Fade existing flight trail pixels
        next_trail: List[list] = []
        for tr in self._trail:
            tr[3] -= 16
            if tr[3] > 8:
                next_trail.append(tr)
        self._trail = next_trail

        # During Phase 4 (flight), spawn pixel trail squares
        if elapsed >= 2.80:
            t_fly = min(1.0, (elapsed - 2.80) / 0.65)
            ease = 1.0 - (1.0 - t_fly) ** 3
            cx = self._center.x() + (self._target_pt.x() - self._center.x()) * ease
            cy = self._center.y() + (self._target_pt.y() - self._center.y()) * ease - math.sin(t_fly * math.pi) * 65.0
            for _ in range(3):
                ox = random.uniform(-10, 10)
                oy = random.uniform(-10, 10)
                self._trail.append([round((cx + ox) / 4) * 4, round((cy + oy) / 4) * 4, random.choice((6, 8, 10)), 235])

        self.update()

    def paintEvent(self, _event) -> None:
        elapsed = time.monotonic() - self._start_ts
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        cx, cy = self._center.x(), self._center.y()

        # Subtle dark veil during rift & loading, fading out during flight
        if elapsed < 2.80:
            veil_a = int(min(1.0, elapsed / 0.25) * 185)
        else:
            t_fly = min(1.0, (elapsed - 2.80) / 0.65)
            veil_a = int((1.0 - t_fly) * 165)
        if veil_a > 2:
            p.fillRect(QRectF(0, 0, w, h), QColor(2, 6, 14, veil_a))

        # PHASE 1: Pixel-art Space Rift tearing open (0.00 - 0.55s)
        if elapsed < 0.90:
            open_t = min(1.0, elapsed / 0.50)
            fade_t = 1.0 if elapsed < 0.55 else max(0.0, 1.0 - (elapsed - 0.55) / 0.35)
            rift_half_w = (220.0 + open_t * 140.0) * open_t
            rift_half_h = (68.0 * open_t) * fade_t
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(len(self._rift_pts)):
                nx, jy = self._rift_pts[i]
                px = round((cx + nx * rift_half_w) / 6) * 6
                py = round((cy + jy) / 6) * 6
                blk_h = max(6.0, round((rift_half_h * (1.0 - abs(nx) * 0.72)) / 6) * 6)
                p.setBrush(self._mix_color(abs(nx), int(150 * fade_t)))
                p.drawRect(QRectF(px - 6, py - blk_h, 12, blk_h * 2))
                p.setBrush(QColor(240, 250, 255, int(235 * fade_t)))
                p.drawRect(QRectF(px - 4, py - 4, 8, 8))

        # Draw pixel-art flight trail behind Small Orb in Phase 4
        if self._trail:
            p.setPen(Qt.PenStyle.NoPen)
            for tx, ty, ts, ta in self._trail:
                p.setBrush(self._mix_color(0.25, int(ta)))
                p.drawRect(QRectF(tx - ts / 2, ty - ts / 2, ts, ts))
                p.setBrush(QColor(255, 255, 255, int(ta * 0.7)))
                p.drawRect(QRectF(tx - ts / 4, ty - ts / 4, ts / 2, ts / 2))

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
        self._timer.setInterval(22)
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
        self._timer.setInterval(20)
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
    """Emits glowing pixel squares from a clicked button and assembles them into a target window."""

    TOTAL_SEC = 0.42

    def __init__(
        self,
        origin_pt: QPointF,
        target_rect: QRectF,
        theme_start: str = "#38bdf8",
        theme_end: str = "#0d47a1",
    ) -> None:
        super().__init__(None)
        self._c_light = QColor(theme_start or "#38bdf8")
        self._c_deep = QColor(theme_end or "#0d47a1")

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

        rng = random.Random(4242)
        self._particles: List[list] = []
        for i in range(36):
            # Target points distributed along the target window perimeter & center
            edge = i % 4
            if edge == 0:
                tx, ty = tr.left() + rng.random() * tr.width(), tr.top()
            elif edge == 1:
                tx, ty = tr.left() + rng.random() * tr.width(), tr.bottom()
            elif edge == 2:
                tx, ty = tr.left(), tr.top() + rng.random() * tr.height()
            else:
                tx, ty = tr.right(), tr.top() + rng.random() * tr.height()
            self._particles.append([sx, sy, tx, ty, rng.choice((6.0, 8.0, 10.0)), rng.random()])

        self._start_ts = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setInterval(20)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._start_ts = time.monotonic()
        self.show()
        self.raise_()
        self._timer.start()

    def _tick(self) -> None:
        if (time.monotonic() - self._start_ts) >= self.TOTAL_SEC:
            self._timer.stop()
            self.close()
            return
        self.update()

    def paintEvent(self, _event) -> None:
        t = min(1.0, (time.monotonic() - self._start_ts) / self.TOTAL_SEC)
        ease = 1.0 - (1.0 - t) ** 3
        alpha = int((1.0 - max(0.0, t - 0.6) / 0.4) * 235)
        p = QPainter(self)
        p.setPen(Qt.PenStyle.NoPen)
        for sx, sy, tx, ty, sz, mix in self._particles:
            x = sx + (tx - sx) * ease
            y = sy + (ty - sy) * ease - math.sin(t * math.pi) * 28.0
            cr = int(self._c_light.red() * (1 - mix) + self._c_deep.red() * mix)
            cg = int(self._c_light.green() * (1 - mix) + self._c_deep.green() * mix)
            cb = int(self._c_light.blue() * (1 - mix) + self._c_deep.blue() * mix)
            p.setBrush(QColor(cr, cg, cb, alpha))
            p.drawRect(QRectF(x - sz / 2, y - sz / 2, sz, sz))
            p.setBrush(QColor(245, 252, 255, int(alpha * 0.7)))
            p.drawRect(QRectF(x - sz / 4, y - sz / 4, sz / 2, sz / 2))
        if t > 0.45:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(self._c_light.red(), self._c_light.green(), self._c_light.blue(), int((1.0 - t) * 280)), 2.0))
            p.drawRoundedRect(self._target_rect, 14.0, 14.0)


