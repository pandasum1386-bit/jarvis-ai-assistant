"""Google Antigravity pixel-accurate dark theme, vector icons, and bilingual strings."""

from __future__ import annotations

from typing import Dict

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

# Exact Google Antigravity Dark Palette (sampled from reference screenshots)
COLORS: Dict[str, str] = {
    "bg_main": "#131314",
    "bg_sidebar": "#18181a",
    "bg_card": "#1e1f20",
    "bg_card_alt": "#1a1b1e",
    "bg_hover": "#242528",
    "bg_active": "#28292c",
    "bg_input": "#1e1f20",
    "border_subtle": "#27282c",
    "border_card": "#2e3035",
    "border_focus": "#3b82f6",
    "accent_blue": "#3b82f6",
    "accent_blue_hover": "#2563eb",
    "accent_blue_bg": "rgba(59, 130, 246, 0.08)",
    "text_primary": "#eceef2",
    "text_secondary": "#a1a7b3",
    "text_muted": "#6e7480",
    "green_diff": "#4ade80",
    "red_diff": "#f87171",
    "purple_avatar": "#8b5cf6",
}

STRINGS: Dict[str, Dict[str, str]] = {
    "zh-TW": {
        "new_chat": "新增對話",
        "automations": "自動化",
        "plugins": "外掛程式",
        "idle": "閒置",
        "settings": "設定",
        "search_settings": "搜尋設定",
        "preferences": "偏好設定",
        "general": "一般",
        "general_sub": "設定介面版面配置、對話輸入、應用程式行為及工作區預設值。",
        "appearance": "外觀",
        "appearance_sub": "自訂語言、介面主題與顯示設定。",
        "voice": "語音",
        "voice_sub": "設定語音辨識 (STT) 與語音合成 (TTS) 引擎。",
        "shortcuts": "鍵盤快速鍵",
        "shortcuts_sub": "檢視與設定常用操作快速鍵。",
        "notifications": "通知",
        "notifications_sub": "管理工作完成與系統提示通知。",
        "agent": "代理",
        "models": "模型",
        "models_sub": "連接 DeepSeek API v3 / Reasoner、Ollama 本地模型及所有 OpenAI / Gemini / Claude 相容 API。",
        "usage": "用量",
        "usage_sub": "即時監控 Token 用量、DeepSeek 快取命中率與推論速度。",
        "permissions": "權限",
        "permissions_sub": "控制沙盒權限、檔案修改確認與允許的應用程式。",
        "browser": "瀏覽器",
        "browser_sub": "設定網頁搜尋與網頁內容擷取行為。",
        "system": "系統",
        "exec_env": "執行環境",
        "exec_env_sub": "設定工作區資料夾、Ollama 自動啟動與 MCP 伺服器。",
        "projects": "專案",
        "unassigned_projects": "未歸入專案",
        "surface_layout": "介面版面配置",
        "knowledge_work": "知識工作",
        "knowledge_work_desc": "適合研究、寫作和日常工作的簡化介面。",
        "software_eng": "軟體工程",
        "software_eng_desc": "適合編寫程式碼、使用開發人員工具與管理代理的完整介面。",
        "input_box": "輸入框",
        "queue_messages": "佇列訊息",
        "queue_messages_desc": "設定傳送後續訊息的時機。",
        "queue_opt": "排入佇列",
        "send_now_opt": "立即傳送",
        "send_message": "傳送訊息",
        "send_message_desc": "選擇在對話輸入框中傳送訊息的按鍵。",
        "enter_key": "Enter 鍵",
        "ctrl_enter_key": "Ctrl + Enter 鍵",
        "application": "應用程式",
        "prevent_sleep": "防止休眠",
        "prevent_sleep_desc": "在應用程式執行期間防止電腦進入休眠。",
        "keep_in_tray": "保留在選單列",
        "keep_in_tray_desc": "關閉所有視窗後，仍可從選單列存取應用程式，並讓應用程式在背景繼續執行。",
        "auto_updates": "自動檢查更新",
        "auto_updates_desc": "有新的可用更新時，自動提示您重新啟動應用程式。停用後，您可以從應用程式選單手動檢查更新。",
        "composer_placeholder": "詢問任何問題，輸入 @ 提及檔案，輸入 / 使用指令...",
        "review": "審查",
        "changed_files": "已變更 {n} 個檔案",
        "provider": "API 提供者",
        "api_key": "API 金鑰 (API Key)",
        "base_url": "API 端點網址 (Base URL)",
        "model_name": "模型名稱 (Model)",
        "fetch_models": "取得模型列表",
        "test_conn": "測試連線",
        "save_apply": "儲存並套用",
        "workspace_dir": "工作區資料夾",
        "browse": "瀏覽...",
        "language": "介面語言",
        "user_name": "使用者名稱",
        "user_email": "電子郵件",
        "no_conversations": "尚無對話紀錄",
        "welcome_title": "有什麼我可以幫您的嗎？",
        "welcome_sub": "已連接 DeepSeek API v3、Ollama 與多模型代理引擎，支援程式碼編寫、檔案讀寫、終端機與電腦操作。",
    },
    "en": {
        "new_chat": "New Conversation",
        "automations": "Automations",
        "plugins": "Plugins",
        "idle": "Idle",
        "settings": "Settings",
        "search_settings": "Search settings",
        "preferences": "Preferences",
        "general": "General",
        "general_sub": "Configure surface layout, chat input, application behavior, and workspace defaults.",
        "appearance": "Appearance",
        "appearance_sub": "Customize language, theme, and display preferences.",
        "voice": "Voice",
        "voice_sub": "Configure speech-to-text (STT) and text-to-speech (TTS) engines.",
        "shortcuts": "Keyboard Shortcuts",
        "shortcuts_sub": "View and manage keyboard shortcuts.",
        "notifications": "Notifications",
        "notifications_sub": "Manage task completion and system notifications.",
        "agent": "Agent",
        "models": "Models",
        "models_sub": "Connect DeepSeek API v3 / Reasoner, local Ollama models, and any OpenAI / Gemini / Claude compatible API.",
        "usage": "Usage",
        "usage_sub": "Monitor token usage, DeepSeek cache hit rate, and inference speed.",
        "permissions": "Permissions",
        "permissions_sub": "Control sandbox policy, file write confirmations, and allowed applications.",
        "browser": "Browser",
        "browser_sub": "Configure web search and webpage fetching behavior.",
        "system": "System",
        "exec_env": "Execution Environment",
        "exec_env_sub": "Configure workspace directory, Ollama auto-start, and MCP servers.",
        "projects": "Projects",
        "unassigned_projects": "Unassigned Projects",
        "surface_layout": "Surface Layout",
        "knowledge_work": "Knowledge Work",
        "knowledge_work_desc": "Simplified interface for research, writing, and everyday tasks.",
        "software_eng": "Software Engineering",
        "software_eng_desc": "Full interface for coding, developer tools, and managing agents.",
        "input_box": "Input Box",
        "queue_messages": "Queue Messages",
        "queue_messages_desc": "Set when follow-up messages are sent.",
        "queue_opt": "Queue",
        "send_now_opt": "Send immediately",
        "send_message": "Send Message",
        "send_message_desc": "Choose which key sends messages in the chat input.",
        "enter_key": "Enter",
        "ctrl_enter_key": "Ctrl + Enter",
        "application": "Application",
        "prevent_sleep": "Prevent Sleep",
        "prevent_sleep_desc": "Prevent computer from sleeping while the application is running.",
        "keep_in_tray": "Keep in Menu Bar",
        "keep_in_tray_desc": "Keep running in the background and accessible from the system tray after closing windows.",
        "auto_updates": "Auto Check Updates",
        "auto_updates_desc": "Automatically prompt to restart when a new update is available.",
        "composer_placeholder": "Ask anything, @ to mention files, / for commands...",
        "review": "Review",
        "changed_files": "Changed {n} files",
        "provider": "API Provider",
        "api_key": "API Key",
        "base_url": "Base URL",
        "model_name": "Model Name",
        "fetch_models": "Fetch Models",
        "test_conn": "Test Connection",
        "save_apply": "Save & Apply",
        "workspace_dir": "Workspace Folder",
        "browse": "Browse...",
        "language": "UI Language",
        "user_name": "Display Name",
        "user_email": "Email",
        "no_conversations": "No conversations yet",
        "welcome_title": "What can I help you build today?",
        "welcome_sub": "Powered by DeepSeek API v3, Ollama, and multi-provider agent runtime with file editing, shell, web, and computer use.",
    },
}


def tr(lang: str, key: str, **kwargs) -> str:
    table = STRINGS.get(lang, STRINGS["zh-TW"])
    text = table.get(key) or STRINGS["en"].get(key) or key
    return text.format(**kwargs) if kwargs else text


def make_antigravity_logo(size: int = 22) -> QIcon:
    """Draw the stylized Google Antigravity 'A' delta mark."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Outer glowing delta arch
    pen = QPen(QColor("#eceef2"), max(1.8, size * 0.11), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    path = QPainterPath()
    path.moveTo(size * 0.18, size * 0.84)
    path.quadTo(size * 0.50, size * 0.08, size * 0.82, size * 0.84)
    p.drawPath(path)

    # Inner floating blue/white curve
    pen2 = QPen(QColor("#60a5fa"), max(1.4, size * 0.09), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen2)
    path2 = QPainterPath()
    path2.moveTo(size * 0.30, size * 0.66)
    path2.quadTo(size * 0.50, size * 0.44, size * 0.70, size * 0.66)
    p.drawPath(path2)
    p.end()
    return QIcon(pm)


def make_sparkle_icon(size: int = 16, color: str = "#60a5fa") -> QIcon:
    """Draw a 4-point Gemini/DeepSeek sparkle icon."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    cx, cy = size / 2.0, size / 2.0
    r = size * 0.42
    ir = size * 0.14
    path = QPainterPath()
    path.moveTo(cx, cy - r)
    path.quadTo(cx + ir * 0.3, cy - ir * 0.3, cx + r, cy)
    path.quadTo(cx + ir * 0.3, cy + ir * 0.3, cx, cy + r)
    path.quadTo(cx - ir * 0.3, cy + ir * 0.3, cx - r, cy)
    path.quadTo(cx - ir * 0.3, cy - ir * 0.3, cx, cy - r)
    p.drawPath(path)
    p.end()
    return QIcon(pm)


GLOBAL_QSS = f"""
QWidget {{
    background-color: {COLORS['bg_main']};
    color: {COLORS['text_primary']};
    font-family: "Segoe UI", "Microsoft JhengHei UI", "PingFang TC", -apple-system, sans-serif;
    font-size: 13px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 7px;
    margin: 2px 0;
}}
QScrollBar::handle:vertical {{
    background: #2f3136;
    border-radius: 3px;
    min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{
    background: #42454c;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    height: 6px;
    background: transparent;
}}
QScrollBar::handle:horizontal {{
    background: #2f3136;
    border-radius: 3px;
}}
QMenu {{
    background-color: #1e1f22;
    border: 1px solid #303238;
    border-radius: 8px;
    padding: 4px;
    color: {COLORS['text_primary']};
}}
QMenu::item {{
    padding: 6px 14px;
    border-radius: 5px;
}}
QMenu::item:selected {{
    background-color: #2b2d33;
}}
QToolTip {{
    background-color: #232428;
    color: {COLORS['text_primary']};
    border: 1px solid #35373e;
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 12px;
}}
"""
