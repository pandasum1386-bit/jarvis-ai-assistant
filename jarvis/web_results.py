"""Holographic Web Results window: shows photos + browsed text when JARVIS searches the internet."""

from __future__ import annotations

import html
import re
import webbrowser
from typing import Any, Dict, List

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QUrl
from PySide6.QtGui import QCursor, QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

WEB_QSS = """
QFrame#webShell {
    background: rgba(4, 16, 28, 236);
    border: 1px solid rgba(0, 229, 255, 150);
    border-radius: 10px;
}
QLabel#webTitle { color: #8ff3ff; font: bold 13px 'Segoe UI'; letter-spacing: 2px; }
QLabel#webQuery { color: #e8fbff; font: 12px 'Segoe UI'; }
QTextBrowser {
    background: rgba(0, 30, 46, 160);
    border: 1px solid rgba(0, 229, 255, 70);
    border-radius: 6px;
    color: #d8f6ff;
    font: 12px 'Segoe UI';
    padding: 6px;
}
QPushButton {
    background: rgba(0, 229, 255, 30);
    color: #bff6ff;
    border: 1px solid rgba(0, 229, 255, 140);
    border-radius: 5px;
    padding: 4px 12px;
    font: bold 11px 'Segoe UI';
}
QPushButton:hover { background: rgba(0, 229, 255, 70); }
QScrollArea { background: transparent; border: none; }
QLabel#webImg {
    border: 1px solid rgba(0, 229, 255, 110);
    border-radius: 6px;
    background: rgba(0, 20, 34, 200);
}
QLabel#webImg:hover { border: 1px solid #8ff3ff; }
"""


class _ClickableImage(QLabel):
    def __init__(self, link: str, on_open=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._link = link
        self._on_open = on_open
        self.setObjectName("webImg")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if self._link:
            if self._on_open is not None:
                self._on_open(self._link)
            else:
                QDesktopServices.openUrl(QUrl(self._link))
        super().mousePressEvent(event)


class WebResultsWindow(QWidget):
    """Frameless always-on-top HUD panel with J.A.R.V.I.S. conclusion, graphs/images, and sources."""

    def __init__(self, get_browser=None) -> None:
        super().__init__(None)
        self._get_browser = get_browser
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(WEB_QSS)
        self.resize(660, 620)
        self._drag_pos = None
        self._primary_url = ""

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        shell = QFrame(self)
        shell.setObjectName("webShell")
        outer.addWidget(shell)

        lay = QVBoxLayout(shell)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(8)

        header = QHBoxLayout()
        self.title_lbl = QLabel("WEB INTEL // J.A.R.V.I.S.")
        self.title_lbl.setObjectName("webTitle")
        header.addWidget(self.title_lbl)
        header.addStretch(1)
        self.open_btn = QPushButton("OPEN IN BROWSER")
        self.open_btn.clicked.connect(self._open_primary)
        header.addWidget(self.open_btn)
        close_btn = QPushButton("✕")
        close_btn.setFixedWidth(34)
        close_btn.clicked.connect(self.hide)
        header.addWidget(close_btn)
        lay.addLayout(header)

        self.query_lbl = QLabel("")
        self.query_lbl.setObjectName("webQuery")
        self.query_lbl.setWordWrap(True)
        lay.addWidget(self.query_lbl)

        from .holo_hud import COL_CYAN as _H_CYAN, COL_EMERALD as _H_GREEN

        _c_acc = _H_GREEN.name()
        _c_bd = _H_CYAN.name()
        self.conclusion_lbl = QLabel("K.A.U.L. CONCLUSION & EXPLANATION")
        self.conclusion_lbl.setStyleSheet(f"color: {_c_acc}; font: bold 10px 'Consolas'; letter-spacing: 1.4px;")
        lay.addWidget(self.conclusion_lbl)

        self.conclusion_box = QTextBrowser()
        self.conclusion_box.setMaximumHeight(130)
        self.conclusion_box.setStyleSheet(
            f"background: rgba(8, 16, 26, 200); border: 1px solid {_c_bd}; "
            "border-radius: 6px; color: #f4f8ff; font: 12px 'Microsoft YaHei UI', 'Segoe UI'; padding: 6px;"
        )
        lay.addWidget(self.conclusion_box)

        self.img_hdr = QLabel("📊 FOUND GRAPHS & IMAGES")
        self.img_hdr.setStyleSheet("color: #7fe9ff; font: bold 10px 'Consolas'; letter-spacing: 1.4px;")
        lay.addWidget(self.img_hdr)

        self.img_scroll = QScrollArea()
        self.img_scroll.setWidgetResizable(True)
        self.img_scroll.setFixedHeight(150)
        self.img_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.img_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.img_host = QWidget()
        self.img_row = QHBoxLayout(self.img_host)
        self.img_row.setContentsMargins(0, 0, 0, 0)
        self.img_row.setSpacing(8)
        self.img_scroll.setWidget(self.img_host)
        lay.addWidget(self.img_scroll)

        self.src_hdr = QLabel("🔎 SOURCES & REFERENCES")
        self.src_hdr.setStyleSheet("color: #7aa9b8; font: bold 10px 'Consolas'; letter-spacing: 1.4px;")
        lay.addWidget(self.src_hdr)

        self.text_view = QTextBrowser()
        self.text_view.setOpenExternalLinks(True)
        lay.addWidget(self.text_view, 1)

    # -- dragging ---------------------------------------------------------
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def _open_url(self, url: str) -> None:
        if not url:
            return
        choice = self._get_browser() if self._get_browser is not None else "default"
        try:
            from .tools import open_url_in_preferred_browser

            open_url_in_preferred_browser(url, choice)
        except Exception:
            webbrowser.open(url, new=0)

    def _open_primary(self) -> None:
        self._open_url(self._primary_url)

    def set_conclusion(self, text: str) -> None:
        clean = (text or "").strip()
        if clean:
            self.conclusion_box.setHtml(
                f"<p style='color:#e8fff8;margin:0'>{html.escape(clean).replace(chr(10), '<br>')}</p>"
            )

    def show_conclusion_only(self, query: str, conclusion: str) -> None:
        self.title_lbl.setText("INTEL & CONCLUSION // J.A.R.V.I.S.")
        self.query_lbl.setText(f"▸ {query}" if query else "▸ J.A.R.V.I.S. Explanation")
        self._primary_url = ""
        self.open_btn.setVisible(False)
        self.img_hdr.setVisible(False)
        self.img_scroll.setVisible(False)
        self.src_hdr.setVisible(False)
        self.text_view.setVisible(False)
        self.conclusion_box.setMaximumHeight(420)
        self.set_conclusion(conclusion)
        self._place_and_show()

    # -- content ----------------------------------------------------------
    def _clear_images(self) -> None:
        while self.img_row.count():
            item = self.img_row.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def show_results(self, payload: Dict[str, Any]) -> None:
        kind = str(payload.get("kind", "search"))
        query = str(payload.get("query", ""))
        self._primary_url = str(payload.get("url", ""))
        self.open_btn.setVisible(bool(self._primary_url))
        self.src_hdr.setVisible(True)
        self.text_view.setVisible(True)
        self.conclusion_box.setMaximumHeight(130)
        self.title_lbl.setText("WEB SEARCH // J.A.R.V.I.S." if kind == "search" else "WEB PAGE // J.A.R.V.I.S.")
        self.query_lbl.setText(f"▸ {query}")

        conclusion = str(payload.get("conclusion", "")).strip()
        if conclusion:
            self.set_conclusion(conclusion)
        else:
            self.conclusion_box.setHtml(
                "<p style='color:#8ff3ff;margin:0'><i>🧠 J.A.R.V.I.S. is synthesizing his conclusion &amp; explanation in his own words...</i></p>"
            )

        self._clear_images()
        images: List[Dict[str, Any]] = list(payload.get("images") or [])
        shown = 0
        for img in images:
            data = img.get("data")
            if not data:
                continue
            pix = QPixmap()
            if not pix.loadFromData(bytes(data)):
                continue
            lbl = _ClickableImage(str(img.get("link") or img.get("src") or ""), on_open=self._open_url)
            lbl.setFixedSize(190, 132)
            lbl.setPixmap(pix.scaled(186, 128, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            self.img_row.addWidget(lbl)
            shown += 1
        self.img_row.addStretch(1)
        self.img_hdr.setVisible(shown > 0)
        self.img_scroll.setVisible(shown > 0)

        parts: List[str] = []
        for r in payload.get("results") or []:
            title = html.escape(" ".join(str(r.get("title", "")).split()))
            raw_url = str(r.get("url", "")).strip()
            url = html.escape(raw_url, quote=True)
            domain = html.escape(re.sub(r"^https?://(?:www\.)?", "", raw_url).split("/")[0]) if raw_url else ""
            snippet = html.escape(" ".join(str(r.get("snippet", "")).split())[:220])
            if not title:
                continue
            parts.append(
                f"<div style='margin:0 0 10px 0;padding:7px 9px;background:rgba(8,32,52,165);"
                f"border:1px solid rgba(56,190,245,85);border-radius:6px'>"
                f"<a href='{url}' style='color:#7fe9ff;font-weight:bold;text-decoration:none;font-size:12px'>{title}</a>"
                + (f"<br><span style='color:#69b8d4;font-size:10px'>{domain}</span>" if domain else "")
                + (f"<br><span style='color:#d8f4ff;font-size:11px'>{snippet}</span>" if snippet else "")
                + "</div>"
            )
        text = str(payload.get("text", "")).strip()
        if text:
            # Collapse excessive blank lines & noisy spacing
            cleaned = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]{2,}", " ", text))
            safe = html.escape(cleaned[:4000]).replace("\n", "<br>")
            parts.append(f"<div style='color:#d8f6ff;font-size:11px;line-height:1.45'>{safe}</div>")
        if not parts:
            safe_q = html.escape(query or "Web Result")
            safe_u = html.escape(self._primary_url or "", quote=True)
            link_html = f"<br><a href='{safe_u}' style='color:#7fe9ff'>{safe_u}</a>" if safe_u else ""
            parts.append(f"<p style='color:#d8f6ff'><b>{safe_q}</b>{link_html}</p>")
        self.text_view.setHtml("".join(parts))

        self._place_and_show()

    def _place_and_show(self) -> None:
        if not self.isVisible():
            screen = QApplication.primaryScreen()
            if screen is not None:
                geo = screen.availableGeometry()
                self.move(geo.right() - self.width() - 160, geo.top() + 80)
            self.setWindowOpacity(0.0)
            self.show()
            anim = QPropertyAnimation(self, b"windowOpacity", self)
            anim.setDuration(240)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._fade = anim
            anim.start()
        self.raise_()
        self.activateWindow()
