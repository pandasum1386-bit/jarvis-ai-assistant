"""Lightweight Gmail (IMAP) and Google Calendar (iCal URL) connector + holographic settings dialog."""

from __future__ import annotations

import email
import imaplib
import re
from datetime import datetime, timedelta
from email.header import decode_header
from typing import Dict, List

import requests
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from .config import JarvisConfig


def _decode_mime(raw: str) -> str:
    if not raw:
        return ""
    parts = []
    for chunk, enc in decode_header(raw):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(enc or "utf-8", errors="replace"))
        else:
            parts.append(str(chunk))
    return "".join(parts).strip()


def fetch_gmail_unread(email_addr: str, app_password: str, limit: int = 8) -> List[Dict[str, str]]:
    """Fetch recent unread emails via Gmail IMAP SSL."""
    addr = (email_addr or "").strip()
    pw = (app_password or "").replace(" ", "").strip()
    if not addr or not pw:
        raise ValueError("Gmail address and App Password are required.")
    out: List[Dict[str, str]] = []
    mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=12)
    try:
        mail.login(addr, pw)
        mail.select("INBOX")
        status, data = mail.search(None, "UNSEEN")
        if status != "OK" or not data or not data[0]:
            return []
        ids = data[0].split()[-limit:][::-1]
        for mid in ids:
            st, msg_data = mail.fetch(mid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            if st != "OK" or not msg_data:
                continue
            raw_hdr = b""
            for item in msg_data:
                if isinstance(item, tuple) and len(item) >= 2:
                    raw_hdr = item[1]
                    break
            msg = email.message_from_bytes(raw_hdr)
            out.append(
                {
                    "from": _decode_mime(msg.get("From", "")),
                    "subject": _decode_mime(msg.get("Subject", "(No Subject)")),
                    "date": str(msg.get("Date", "")).strip(),
                }
            )
    finally:
        try:
            mail.logout()
        except Exception:
            pass
    return out


def fetch_gcal_events(ics_url: str, days: int = 7) -> List[Dict[str, str]]:
    """Fetch upcoming events from a Google Calendar private iCal (.ics) URL."""
    url = (ics_url or "").strip()
    if not url:
        raise ValueError("Google Calendar iCal URL is required.")
    resp = requests.get(url, timeout=12)
    resp.raise_for_status()
    raw = re.sub(r"\r?\n[ \t]", "", resp.text)
    now = datetime.now()
    cutoff = now + timedelta(days=max(1, int(days)))
    events: List[Dict[str, str]] = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", raw, flags=re.S):
        sm = re.search(r"^SUMMARY(?:;[^:]*)?:(.*)$", block, flags=re.M)
        dm = re.search(r"^DTSTART(?:;[^:]*)?:(.*)$", block, flags=re.M)
        lm = re.search(r"^LOCATION(?:;[^:]*)?:(.*)$", block, flags=re.M)
        if not sm or not dm:
            continue
        dt_str = dm.group(1).strip().rstrip("Z")
        dt_val = None
        for fmt in ("%Y%m%dT%H%M%S", "%Y%m%d"):
            try:
                dt_val = datetime.strptime(dt_str[:15], fmt)
                break
            except ValueError:
                continue
        if dt_val is None:
            continue
        if dt_val < now - timedelta(hours=12) or dt_val > cutoff:
            continue
        events.append(
            {
                "start": dt_val.strftime("%Y-%m-%d %H:%M"),
                "summary": sm.group(1).strip().replace("\\,", ","),
                "location": lm.group(1).strip().replace("\\,", ",") if lm else "",
            }
        )
    events.sort(key=lambda e: e["start"])
    return events[:15]


class GoogleConnectDialog(QDialog):
    """Holographic dialog to connect Gmail (App Password) and Google Calendar (iCal URL)."""

    def __init__(self, config: JarvisConfig, parent=None) -> None:
        super().__init__(parent)
        self._config = config
        self.setWindowTitle("Connect Gmail & Google Calendar")
        self.resize(520, 260)
        _code_on = bool(getattr(config, "code_mode", False))
        _agent_on = bool(getattr(config, "agent_mode", False)) and not _code_on
        if _code_on:
            _bg, _fg, _lbl, _inp, _ibd, _btn, _bbg, _hbg = (
                "#061c12", "#ecfdf5", "#a7f3d0", "#0b2e1e", "#228b5b",
                "#dcfce7", "rgba(74,222,128,46)", "rgba(74,222,128,90)",
            )
        elif _agent_on:
            _bg, _fg, _lbl, _inp, _ibd, _btn, _bbg, _hbg = (
                "#1c0608", "#fff0ee", "#ffc2b8", "#2d0b10", "#b83232",
                "#ffe4e0", "rgba(255,107,107,46)", "rgba(255,107,107,90)",
            )
        else:
            _bg, _fg, _lbl, _inp, _ibd, _btn, _bbg, _hbg = (
                "#061322", "#dff4ff", "#bceeff", "#0a2036", "#1e6288",
                "#bff6ff", "rgba(0,229,255,32)", "rgba(0,229,255,70)",
            )
        self.setStyleSheet(
            f"QDialog {{ background: {_bg}; color: {_fg}; font-family: 'Microsoft YaHei UI', 'Segoe UI'; }}"
            f"QLabel {{ color: {_lbl}; font-size: 11px; }}"
            f"QLineEdit {{ background: {_inp}; color: {_fg}; border: 1px solid {_ibd}; border-radius: 6px; padding: 5px; }}"
            f"QPushButton {{ background: {_bbg}; color: {_btn}; border: 1px solid {_ibd}; border-radius: 6px; padding: 5px 12px; font-weight: bold; }}"
            f"QPushButton:hover {{ background: {_hbg}; }}"
        )

        lay = QVBoxLayout(self)
        info = QLabel(
            "Connect Gmail using a Google App Password (myaccount.google.com/apppasswords) "
            "and Google Calendar using your Secret iCal URL (Calendar Settings -> Integrate calendar)."
        )
        info.setWordWrap(True)
        lay.addWidget(info)

        form = QFormLayout()
        self.gmail_edit = QLineEdit(getattr(config, "gmail_address", ""))
        self.gmail_edit.setPlaceholderText("yourname@gmail.com")
        form.addRow("Gmail Address:", self.gmail_edit)

        self.pw_edit = QLineEdit(getattr(config, "gmail_app_password", ""))
        self.pw_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw_edit.setPlaceholderText("16-character Google App Password")
        form.addRow("Gmail App Password:", self.pw_edit)

        self.cal_edit = QLineEdit(getattr(config, "gcal_ics_url", ""))
        self.cal_edit.setPlaceholderText("https://calendar.google.com/calendar/ical/.../basic.ics")
        form.addRow("Google Calendar iCal:", self.cal_edit)
        lay.addLayout(form)

        self.status_lbl = QLabel("")
        self.status_lbl.setWordWrap(True)
        lay.addWidget(self.status_lbl)

        row = QHBoxLayout()
        test_g_btn = QPushButton("TEST GMAIL")
        test_g_btn.clicked.connect(self._test_gmail)
        test_c_btn = QPushButton("TEST CALENDAR")
        test_c_btn.clicked.connect(self._test_cal)
        row.addWidget(test_g_btn)
        row.addWidget(test_c_btn)
        row.addStretch(1)
        save_btn = QPushButton("SAVE")
        save_btn.clicked.connect(self._save)
        cancel_btn = QPushButton("CANCEL")
        cancel_btn.clicked.connect(self.reject)
        row.addWidget(save_btn)
        row.addWidget(cancel_btn)
        lay.addLayout(row)

    def _test_gmail(self) -> None:
        try:
            items = fetch_gmail_unread(self.gmail_edit.text(), self.pw_edit.text(), limit=3)
            self.status_lbl.setStyleSheet("color: #00f5a0;")
            self.status_lbl.setText(f"Gmail connected! Unread messages sampled: {len(items)}.")
        except Exception as exc:
            self.status_lbl.setStyleSheet("color: #ff7070;")
            self.status_lbl.setText(f"Gmail test failed: {exc}")

    def _test_cal(self) -> None:
        try:
            evs = fetch_gcal_events(self.cal_edit.text(), days=7)
            self.status_lbl.setStyleSheet("color: #00f5a0;")
            self.status_lbl.setText(f"Calendar connected! Upcoming 7-day events: {len(evs)}.")
        except Exception as exc:
            self.status_lbl.setStyleSheet("color: #ff7070;")
            self.status_lbl.setText(f"Calendar test failed: {exc}")

    def _save(self) -> None:
        self._config.gmail_address = self.gmail_edit.text().strip()
        self._config.gmail_app_password = self.pw_edit.text().strip()
        self._config.gcal_ics_url = self.cal_edit.text().strip()
        self.accept()
