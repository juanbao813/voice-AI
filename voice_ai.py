"""
Voice AI v3.0 — 悬浮语音输入 + AI 处理
无边框置顶小窗 | 音量指示器 | 自定义快捷键 | 三种 AI 处理模式
"""

import tkinter as tk
from tkinter import ttk
import threading
import queue
import os
import sys
import configparser
import math
import struct
import time
import json
import requests

# Vosk 离线语音识别（可选依赖）
VOSK_AVAILABLE = False
try:
    import vosk
    VOSK_AVAILABLE = True
except ImportError:
    vosk = None


# ============================================================
# 配置加载
# ============================================================
def _get_exe_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _load_config():
    config_path = os.path.join(_get_exe_dir(), "voice_ai_config.txt")
    config = configparser.ConfigParser()
    defaults = {
        "api": {"provider": "auto", "base_url": "https://api.openai.com/v1",
                "api_key": "", "model": "gpt-4o-mini", "proxy": ""},
        "ui": {"hotkey": "f10", "auto_paste": "0", "mode": "clean"},
        "theme": {"preset": "暗夜",
                  "bg": "#2d2d2d", "title_bg": "#1e1e1e", "frame": "#3d3d3d",
                  "text": "#e0e0e0", "accent": "#4CAF50", "record": "#f44336",
                  "dim": "#888888", "text_bg": "#252525"},
        "recognition": {"engine": "vosk", "vosk_model_path": ""},
    }
    if not os.path.exists(config_path):
        config.read_dict(defaults)
        with open(config_path, "w", encoding="utf-8") as f:
            config.write(f)
        return config, config_path
    config.read(config_path, encoding="utf-8")
    changed = False
    for sec, items in defaults.items():
        if not config.has_section(sec):
            config.add_section(sec)
            changed = True
        for k, v in items.items():
            if not config.has_option(sec, k):
                config.set(sec, k, v)
                changed = True
    if changed:
        with open(config_path, "w", encoding="utf-8") as f:
            config.write(f)
    return config, config_path


_config, _config_path = _load_config()

# 全局配置变量
API_PROVIDER = _config.get("api", "provider", fallback="auto")
API_BASE_URL = _config.get("api", "base_url")
API_KEY = _config.get("api", "api_key")
API_MODEL = _config.get("api", "model")
API_PROXY = _config.get("api", "proxy", fallback="")
UI_HOTKEY = _config.get("ui", "hotkey")
UI_AUTO_PASTE = _config.getboolean("ui", "auto_paste", fallback=False)
UI_MODE = _config.get("ui", "mode")
RECOGNITION_ENGINE = _config.get("recognition", "engine", fallback="vosk")
VOSK_MODEL_PATH = _config.get("recognition", "vosk_model_path", fallback="")


def _save_config(base_url, api_key, model, hotkey, auto_paste, mode,
                 provider="auto", proxy="",
                 recognition_engine="vosk", vosk_model_path=""):
    global API_BASE_URL, API_KEY, API_MODEL, UI_HOTKEY, UI_AUTO_PASTE, UI_MODE
    global API_PROVIDER, API_PROXY, RECOGNITION_ENGINE, VOSK_MODEL_PATH
    API_BASE_URL = base_url
    API_KEY = api_key
    API_MODEL = model
    API_PROVIDER = provider
    API_PROXY = proxy
    UI_HOTKEY = hotkey
    UI_AUTO_PASTE = auto_paste
    UI_MODE = mode
    RECOGNITION_ENGINE = recognition_engine
    VOSK_MODEL_PATH = vosk_model_path
    config = configparser.ConfigParser()
    config["api"] = {"provider": provider, "base_url": base_url, "api_key": api_key,
                     "model": model, "proxy": proxy}
    config["ui"] = {"hotkey": hotkey, "auto_paste": str(int(auto_paste)), "mode": mode}
    config["recognition"] = {"engine": recognition_engine, "vosk_model_path": vosk_model_path}
    _merge_into_file(config)


def _save_theme(preset, colors):
    global C_BG, C_TITLE_BG, C_FRAME, C_TEXT, C_ACCENT, C_RECORD, C_DIM, C_TEXT_BG
    global C_VOLUME_LOW, C_VOLUME_HIGH
    C_BG = colors["bg"]
    C_TITLE_BG = colors["title_bg"]
    C_FRAME = colors["frame"]
    C_TEXT = colors["text"]
    C_ACCENT = colors["accent"]
    C_RECORD = colors["record"]
    C_DIM = colors["dim"]
    C_TEXT_BG = colors["text_bg"]
    C_VOLUME_LOW = C_ACCENT
    C_VOLUME_HIGH = C_RECORD
    config = configparser.ConfigParser()
    config["api"] = {"provider": API_PROVIDER, "base_url": API_BASE_URL,
                     "api_key": API_KEY, "model": API_MODEL, "proxy": API_PROXY}
    config["ui"] = {"hotkey": UI_HOTKEY, "auto_paste": str(int(UI_AUTO_PASTE)), "mode": UI_MODE}
    config["recognition"] = {"engine": RECOGNITION_ENGINE, "vosk_model_path": VOSK_MODEL_PATH}
    config["theme"] = {"preset": preset}
    config["theme"].update(colors)
    _merge_into_file(config)


def _merge_into_file(new_config):
    """将新配置写入文件，保留未被覆盖的已有 sections"""
    old = configparser.ConfigParser()
    if os.path.exists(_config_path):
        old.read(_config_path, encoding="utf-8")
    for sec in new_config.sections():
        if not old.has_section(sec):
            old.add_section(sec)
        for k, v in new_config.items(sec):
            old.set(sec, k, v)
    with open(_config_path, "w", encoding="utf-8") as f:
        old.write(f)


def _download_vosk_model(target_dir, progress_callback=None):
    """Download and extract the small Chinese Vosk model (~42MB).
    Returns the model path on success, raises on failure."""
    import zipfile
    import urllib.request

    MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip"
    os.makedirs(target_dir, exist_ok=True)
    zip_path = os.path.join(target_dir, "vosk-model-small-cn-0.22.zip")
    extract_dir = os.path.join(target_dir, "vosk-model-small-cn-0.22")

    if os.path.isdir(extract_dir) and os.path.exists(
        os.path.join(extract_dir, "am", "final.mdl")
    ):
        return extract_dir

    def _report(count, block_size, total_size):
        if progress_callback and total_size > 0:
            percent = int(count * block_size * 100 / total_size)
            progress_callback(min(percent, 100))

    urllib.request.urlretrieve(MODEL_URL, zip_path, _report)

    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(target_dir)

    os.remove(zip_path)
    return extract_dir


# ============================================================
# 颜色主题 (可从 config 加载)
# ============================================================
C_BG = _config.get("theme", "bg")
C_TITLE_BG = _config.get("theme", "title_bg")
C_FRAME = _config.get("theme", "frame")
C_TEXT = _config.get("theme", "text")
C_ACCENT = _config.get("theme", "accent")
C_RECORD = _config.get("theme", "record")
C_DIM = _config.get("theme", "dim")
C_TEXT_BG = _config.get("theme", "text_bg")
C_VOLUME_LOW = C_ACCENT
C_VOLUME_MID = "#FFC107"
C_VOLUME_HIGH = C_RECORD

THEME_PRESETS = {
    "暗夜": {"bg": "#2d2d2d", "title_bg": "#1e1e1e", "frame": "#3d3d3d",
             "text": "#e0e0e0", "accent": "#4CAF50", "record": "#f44336",
             "dim": "#888888", "text_bg": "#252525"},
    "深海蓝": {"bg": "#1a2332", "title_bg": "#0d1520", "frame": "#2a3a4a",
              "text": "#d0d8e0", "accent": "#42A5F5", "record": "#EF5350",
              "dim": "#6a7a8a", "text_bg": "#152030"},
    "墨绿": {"bg": "#1e2d24", "title_bg": "#162018", "frame": "#2d3d34",
             "text": "#c8d6cc", "accent": "#66BB6A", "record": "#EF5350",
             "dim": "#6a8a72", "text_bg": "#1a2820"},
    "简约白": {"bg": "#f0f0f0", "title_bg": "#d5d5d5", "frame": "#c8c8c8",
              "text": "#333333", "accent": "#1976D2", "record": "#d32f2f",
              "dim": "#888888", "text_bg": "#ffffff"},
    "薰衣草": {"bg": "#2a2438", "title_bg": "#1d1829", "frame": "#3d3550",
              "text": "#d8d0e8", "accent": "#AB47BC", "record": "#EF5350",
              "dim": "#7a6a8a", "text_bg": "#221e30"},
}

FONT_UI = ("Microsoft YaHei", 9)
FONT_TITLE = ("Microsoft YaHei", 10, "bold")
FONT_TEXT = ("Microsoft YaHei", 10)


# ============================================================
# 热键捕获对话框
# ============================================================
class HotkeyCaptureDialog:
    def __init__(self, parent):
        self.win = tk.Toplevel(parent)
        self.win.title("设置快捷键")
        self.win.geometry("320x150")
        self.win.resizable(False, False)
        self.win.transient(parent)
        self.win.grab_set()
        self.win.configure(bg=C_BG)
        self.result = None

        ttk.Label(self.win, text="请按下你想要的快捷键...",
                  font=("Microsoft YaHei", 11), background=C_BG, foreground=C_TEXT).pack(pady=15)

        self.key_label = ttk.Label(self.win, text="等待按键...",
                                   font=("Microsoft YaHei", 16, "bold"),
                                   background=C_BG, foreground=C_ACCENT)
        self.key_label.pack(pady=10)

        self.win.bind("<KeyPress>", self._on_key)
        self.win.focus_set()

    def _on_key(self, event):
        parts = []
        if event.state & 0x4:
            parts.append("ctrl")
        if event.state & 0x1:
            parts.append("shift")
        if event.state & 0x20000:
            parts.append("alt")
        if event.keysym not in ("Control_L", "Control_R", "Shift_L", "Shift_R",
                                 "Alt_L", "Alt_R", "Win_L", "Win_R"):
            parts.append(event.keysym.lower())
        if parts:
            key = "+".join(parts)
            self.result = key
            self.key_label.config(text=key)
            self.win.after(600, self.win.destroy)


# ============================================================
# Vosk 模型下载对话框
# ============================================================
class ModelDownloadDialog:
    def __init__(self, parent):
        self.win = tk.Toplevel(parent)
        self.win.title("下载语音模型")
        self.win.geometry("420x200")
        self.win.resizable(False, False)
        self.win.transient(parent)
        self.win.grab_set()
        self.win.configure(bg=C_BG)
        self.result_path = None

        tk.Label(self.win, text="Vosk 离线语音识别需要下载中文语音模型（约 42 MB）",
                 font=FONT_UI, bg=C_BG, fg=C_TEXT, wraplength=380
                 ).pack(pady=(15, 5))

        self.status_label = tk.Label(
            self.win, text="点击「下载」开始", font=FONT_UI,
            bg=C_BG, fg=C_DIM
        )
        self.status_label.pack(pady=5)

        self.progress = ttk.Progressbar(
            self.win, mode="determinate", length=350
        )
        self.progress.pack(pady=10)

        btn_frame = ttk.Frame(self.win)
        btn_frame.pack(pady=(0, 10))
        self.download_btn = ttk.Button(
            btn_frame, text="下载", command=self._start_download, width=10
        )
        self.download_btn.pack(side=tk.LEFT, padx=5)
        ttk.Button(
            btn_frame, text="跳过（使用 Google）", command=self.win.destroy, width=20
        ).pack(side=tk.LEFT, padx=5)

    def _start_download(self):
        self.download_btn.config(state=tk.DISABLED)
        self.status_label.config(text="正在下载...", fg=C_ACCENT)

        def _download_thread():
            try:
                target = os.path.join(_get_exe_dir(), "vosk_models")
                path = _download_vosk_model(
                    target,
                    progress_callback=lambda p: self.win.after(
                        0, lambda v=p: self.progress.configure(value=v))
                )
                self.result_path = path
                self.win.after(0, lambda: self.status_label.config(
                    text="下载完成！", fg=C_ACCENT))
                self.win.after(500, self.win.destroy)
            except Exception as e:
                self.win.after(0, lambda: self.status_label.config(
                    text=f"下载失败: {e}", fg=C_RECORD))
                self.win.after(0, lambda: self.download_btn.config(state=tk.NORMAL))

        threading.Thread(target=_download_thread, daemon=True).start()


# ============================================================
# 设置对话框
# ============================================================
class SettingsDialog:
    def __init__(self, parent, on_theme_change):
        self.on_theme_change = on_theme_change
        self._theme_previewed = False
        self._initial_colors = {"bg": C_BG, "title_bg": C_TITLE_BG, "frame": C_FRAME,
                                "text": C_TEXT, "accent": C_ACCENT, "record": C_RECORD,
                                "dim": C_DIM, "text_bg": C_TEXT_BG}
        self.win = tk.Toplevel(parent)
        self.win.title("设置")
        self.win.geometry("500x600")
        self.win.resizable(False, False)
        self.win.transient(parent)
        self.win.grab_set()
        self.win.configure(bg=C_BG)
        self.win.protocol("WM_DELETE_WINDOW", self._on_cancel)

        notebook = ttk.Notebook(self.win)
        notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        tab_api = ttk.Frame(notebook)
        notebook.add(tab_api, text="API 设置")
        self._build_api_tab(tab_api)

        tab_theme = ttk.Frame(notebook)
        notebook.add(tab_theme, text="主题")
        self._build_theme_tab(tab_theme)

        tab_recognition = ttk.Frame(notebook)
        notebook.add(tab_recognition, text="语音识别")
        self._build_recognition_tab(tab_recognition)

        btn_frame = ttk.Frame(self.win)
        btn_frame.pack(pady=(0, 10))
        ttk.Button(btn_frame, text="确定", command=self._on_ok, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="取消", command=self._on_cancel, width=10).pack(side=tk.LEFT, padx=5)

    def _build_api_tab(self, parent):
        frame = ttk.Frame(parent, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)

        # 供应商
        ttk.Label(frame, text="API 类型:", font=FONT_UI).pack(anchor=tk.W)
        self.provider_var = tk.StringVar(value=API_PROVIDER)
        provider_cb = ttk.Combobox(frame, textvariable=self.provider_var,
                                   values=["auto", "openai", "gemini"],
                                   state="readonly", width=18)
        provider_cb.pack(fill=tk.X, pady=(2, 4))
        ttk.Label(frame, text="auto=自动识别 / openai=OpenAI兼容 / gemini=Google Gemini",
                  font=("Microsoft YaHei", 8), foreground=C_DIM).pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(frame, text="Base URL:", font=FONT_UI).pack(anchor=tk.W)
        self.base_url_var = tk.StringVar(value=API_BASE_URL)
        ttk.Entry(frame, textvariable=self.base_url_var, width=45).pack(fill=tk.X, pady=(2, 10))

        ttk.Label(frame, text="API Key:", font=FONT_UI).pack(anchor=tk.W)
        self.api_key_var = tk.StringVar(value=API_KEY)
        key_frame = ttk.Frame(frame)
        key_frame.pack(fill=tk.X, pady=(2, 10))
        self.key_entry = ttk.Entry(key_frame, textvariable=self.api_key_var, show="*", width=38)
        self.key_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.show_key = tk.BooleanVar(value=False)
        ttk.Checkbutton(key_frame, text="显示", variable=self.show_key,
                        command=lambda: self.key_entry.config(
                            show="" if self.show_key.get() else "*")).pack(side=tk.LEFT, padx=5)

        ttk.Label(frame, text="Model:", font=FONT_UI).pack(anchor=tk.W)
        self.model_var = tk.StringVar(value=API_MODEL)
        ttk.Entry(frame, textvariable=self.model_var, width=45).pack(fill=tk.X, pady=(2, 10))

        ttk.Label(frame, text="代理 (Proxy):", font=FONT_UI).pack(anchor=tk.W)
        self.proxy_var = tk.StringVar(value=API_PROXY)
        ttk.Entry(frame, textvariable=self.proxy_var, width=45).pack(fill=tk.X, pady=(2, 4))
        ttk.Label(frame, text="可选。如 http://127.0.0.1:7890（留空则不使用代理）",
                  font=("Microsoft YaHei", 8), foreground=C_DIM).pack(anchor=tk.W, pady=(0, 10))

        # 预设快速填充
        ttk.Label(frame, text="快速填充:", font=FONT_UI).pack(anchor=tk.W)
        quick_frame = ttk.Frame(frame)
        quick_frame.pack(fill=tk.X, pady=(2, 0))
        ttk.Button(quick_frame, text="OpenAI", width=9,
                   command=lambda: self._fill_preset(
                       "openai", "https://api.openai.com/v1", "gpt-4o-mini")).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(quick_frame, text="DeepSeek", width=9,
                   command=lambda: self._fill_preset(
                       "openai", "https://api.deepseek.com/v1", "deepseek-chat")).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(quick_frame, text="Gemini", width=9,
                   command=lambda: self._fill_preset(
                       "gemini", "https://generativelanguage.googleapis.com",
                       "gemini-2.0-flash")).pack(side=tk.LEFT)

    def _fill_preset(self, provider, base_url, model):
        self.provider_var.set(provider)
        self.base_url_var.set(base_url)
        self.model_var.set(model)

    def _build_theme_tab(self, parent):
        frame = ttk.Frame(parent, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="预设主题:", font=FONT_UI).pack(anchor=tk.W)
        self.theme_preset_var = tk.StringVar(value=_config.get("theme", "preset", fallback="暗夜"))
        preset_names = list(THEME_PRESETS.keys()) + ["自定义"]
        preset_cb = ttk.Combobox(frame, textvariable=self.theme_preset_var,
                                 values=preset_names, state="readonly", width=18)
        preset_cb.pack(fill=tk.X, pady=(2, 4))
        preset_cb.bind("<<ComboboxSelected>>", self._on_preset_selected)

        # 颜色字段
        self._theme_color_vars = {}
        color_labels = [
            ("bg", "背景色"), ("title_bg", "标题栏"), ("frame", "边框"),
            ("text", "文字色"), ("accent", "强调色"), ("record", "录音色"),
            ("dim", "次要文字"), ("text_bg", "文本框背景"),
        ]
        self._color_swatches = {}
        color_grid = ttk.Frame(frame)
        color_grid.pack(fill=tk.X, pady=(8, 0))

        for i, (key, label) in enumerate(color_labels):
            row = i // 2
            col = i % 2
            cell = ttk.Frame(color_grid)
            cell.grid(row=row, column=col, sticky=tk.W, padx=(0, 10), pady=3)

            ttk.Label(cell, text=f"{label}:", font=("Microsoft YaHei", 8), width=9).pack(side=tk.LEFT)

            current_map = {"bg": C_BG, "title_bg": C_TITLE_BG, "frame": C_FRAME,
                           "text": C_TEXT, "accent": C_ACCENT, "record": C_RECORD,
                           "dim": C_DIM, "text_bg": C_TEXT_BG}
            var = tk.StringVar(value=current_map[key])
            self._theme_color_vars[key] = var

            swatch = tk.Label(cell, text="   ", bg=current_map[key], relief=tk.RIDGE, width=3,
                             font=("", 1), cursor="hand2")
            swatch.pack(side=tk.LEFT, padx=(4, 4))
            self._color_swatches[key] = swatch

            ttk.Button(cell, text="选择", width=5,
                       command=lambda k=key: self._pick_color(k)).pack(side=tk.LEFT)

        ttk.Label(frame, text="选择预设主题快速切换，或逐项自定义颜色",
                  font=("Microsoft YaHei", 8), foreground=C_DIM).pack(anchor=tk.W, pady=(10, 0))

        ttk.Button(frame, text="🖼 预览主题效果", command=self._preview_theme).pack(pady=(12, 0))

    def _on_preset_selected(self, event=None):
        preset = self.theme_preset_var.get()
        if preset == "自定义":
            return
        colors = THEME_PRESETS.get(preset)
        if colors:
            for key, var in self._theme_color_vars.items():
                var.set(colors.get(key, var.get()))
            for key, color in colors.items():
                if key in self._color_swatches:
                    self._color_swatches[key].config(bg=color)

    def _pick_color(self, key):
        from tkinter import colorchooser
        current = self._theme_color_vars[key].get()
        result = colorchooser.askcolor(color=current, title=f"选择颜色 - {key}", parent=self.win)
        if result and result[1]:
            self._theme_color_vars[key].set(result[1])
            if key in self._color_swatches:
                self._color_swatches[key].config(bg=result[1])
            self.theme_preset_var.set("自定义")

    def _get_current_theme_colors(self):
        return {k: v.get() for k, v in self._theme_color_vars.items()}

    def _preview_theme(self):
        self._theme_previewed = True
        self.on_theme_change(self._get_current_theme_colors())

    def _build_recognition_tab(self, parent):
        frame = ttk.Frame(parent, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)

        # 引擎选择
        ttk.Label(frame, text="识别引擎:", font=FONT_UI).pack(anchor=tk.W)
        self.engine_var = tk.StringVar(value=RECOGNITION_ENGINE)
        engine_frame = ttk.Frame(frame)
        engine_frame.pack(fill=tk.X, pady=(2, 10))
        ttk.Radiobutton(engine_frame, text="Vosk（离线，免费，支持流式）",
                        variable=self.engine_var, value="vosk",
                        command=self._on_engine_change).pack(anchor=tk.W)
        ttk.Radiobutton(engine_frame, text="Google（在线，需联网）",
                        variable=self.engine_var, value="google",
                        command=self._on_engine_change).pack(anchor=tk.W)

        # Vosk 模型设置
        self.vosk_frame = ttk.LabelFrame(frame, text="Vosk 模型", padding=8)
        self.vosk_frame.pack(fill=tk.X, pady=(6, 10))

        ttk.Label(self.vosk_frame, text="模型路径:", font=FONT_UI).pack(anchor=tk.W)
        path_row = ttk.Frame(self.vosk_frame)
        path_row.pack(fill=tk.X, pady=(2, 4))
        self.model_path_var = tk.StringVar(value=VOSK_MODEL_PATH)
        self.model_path_entry = ttk.Entry(
            path_row, textvariable=self.model_path_var, width=38
        )
        self.model_path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(path_row, text="浏览", width=6,
                   command=self._browse_model_path).pack(side=tk.LEFT, padx=4)

        ttk.Button(self.vosk_frame, text="下载中文模型（约 42 MB）",
                   command=self._download_model).pack(anchor=tk.W, pady=(4, 0))

        ttk.Label(self.vosk_frame,
                  text="下载后自动填充路径。也可从 alphacephei.com/vosk/models 手动下载",
                  font=("Microsoft YaHei", 8), foreground=C_DIM, wraplength=360
                  ).pack(anchor=tk.W, pady=(4, 0))

        # Vosk 状态提示
        if not VOSK_AVAILABLE:
            ttk.Label(self.vosk_frame,
                      text="⚠ Vosk 库未安装。请运行: pip install vosk",
                      font=("Microsoft YaHei", 8), foreground=C_RECORD, wraplength=360
                      ).pack(anchor=tk.W, pady=(4, 0))

        self._on_engine_change()

    def _on_engine_change(self):
        state = tk.NORMAL if self.engine_var.get() == "vosk" else tk.DISABLED
        for child in self.vosk_frame.winfo_children():
            try:
                child.configure(state=state)
            except tk.TclError:
                pass

    def _browse_model_path(self):
        from tkinter import filedialog
        path = filedialog.askdirectory(
            title="选择 Vosk 模型目录",
            initialdir=VOSK_MODEL_PATH or os.path.expanduser("~"),
            parent=self.win
        )
        if path:
            self.model_path_var.set(path)

    def _download_model(self):
        dlg = ModelDownloadDialog(self.win)
        self.win.wait_window(dlg.win)
        if dlg.result_path:
            self.model_path_var.set(dlg.result_path)

    def _on_ok(self):
        _save_config(
            base_url=self.base_url_var.get(),
            api_key=self.api_key_var.get(),
            model=self.model_var.get(),
            hotkey=UI_HOTKEY,
            auto_paste=UI_AUTO_PASTE,
            mode=UI_MODE,
            provider=self.provider_var.get(),
            proxy=self.proxy_var.get(),
            recognition_engine=self.engine_var.get(),
            vosk_model_path=self.model_path_var.get(),
        )
        theme_colors = self._get_current_theme_colors()
        _save_theme(self.theme_preset_var.get(), theme_colors)
        if not self._theme_previewed:
            self.on_theme_change(theme_colors)
        self.win.destroy()

    def _on_cancel(self):
        if self._theme_previewed:
            self.on_theme_change(self._initial_colors)
        self.win.destroy()


# ============================================================
# 主应用
# ============================================================
class VoiceAIApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Voice AI")
        self.root.configure(bg=C_BG)

        # 无边框 + 置顶
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)

        # 初始位置：屏幕右上角
        ws = self.root.winfo_screenwidth()
        self.root.geometry(f"420x480+{ws - 440}+60")
        self.root.minsize(360, 350)

        self.is_recording = False
        self.recognizer = None
        self.microphone = None
        self.queue = queue.Queue()
        self.auto_paste_var = tk.BooleanVar(value=UI_AUTO_PASTE)
        self.hotkey_id = None
        self.mode_var = tk.StringVar(value=UI_MODE)
        self.mode_var.trace_add("write", self._on_mode_change)
        self.current_hotkey = UI_HOTKEY
        self._drag_data = {"x": 0, "y": 0}
        self._resize_zone = ""
        self._resize_margin = 6
        self._resize_active = False
        self._theme_widgets = []

        self._init_speech_recognition()
        self._build_ui()
        self._setup_hotkey()
        self._poll_queue()
        self._bind_drag()
        self._bind_resize()

    # ---------- 拖动支持 ----------
    def _bind_drag(self):
        self.title_bar.bind("<Button-1>", self._drag_start)
        self.title_bar.bind("<B1-Motion>", self._drag_move)
        self.title_label.bind("<Button-1>", self._drag_start)
        self.title_label.bind("<B1-Motion>", self._drag_move)

    def _drag_start(self, event):
        self._drag_data["x"] = event.x
        self._drag_data["y"] = event.y
        return "break"

    def _drag_move(self, event):
        x = self.root.winfo_x() + (event.x - self._drag_data["x"])
        y = self.root.winfo_y() + (event.y - self._drag_data["y"])
        self.root.geometry(f"+{x}+{y}")
        return "break"

    # ---------- 窗口边缘调整大小 ----------
    def _bind_resize(self):
        self.root.bind("<Motion>", self._check_resize_edge)
        self.root.bind("<Button-1>", self._on_resize_start, add="+")
        self.root.bind("<B1-Motion>", self._on_resize_move, add="+")
        self.root.bind("<ButtonRelease-1>", self._on_resize_stop, add="+")

    def _check_resize_edge(self, event):
        if self._resize_active:
            return
        x, y = event.x, event.y
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        m = self._resize_margin

        zone = ""
        if x < m:
            zone += "W"
        elif x > w - m:
            zone += "E"
        if y < m:
            zone += "N"
        elif y > h - m:
            zone += "S"

        self._resize_zone = zone
        cursors = {
            "N": "sb_v_double_arrow", "S": "sb_v_double_arrow",
            "E": "sb_h_double_arrow", "W": "sb_h_double_arrow",
            "NE": "top_right_corner", "NW": "top_left_corner",
            "SE": "bottom_right_corner", "SW": "bottom_left_corner",
        }
        self.root.config(cursor=cursors.get(zone, "arrow"))

    def _on_resize_start(self, event):
        if self._resize_zone and not self._resize_active:
            self._resize_active = True
            self._resize_data = {
                "x": event.x_root, "y": event.y_root,
                "w": self.root.winfo_width(), "h": self.root.winfo_height(),
                "rx": self.root.winfo_x(), "ry": self.root.winfo_y(),
            }
            return "break"

    def _on_resize_move(self, event):
        if not self._resize_active:
            return
        d = self._resize_data
        dx = event.x_root - d["x"]
        dy = event.y_root - d["y"]
        zone = self._resize_zone

        new_x, new_y = d["rx"], d["ry"]
        new_w, new_h = d["w"], d["h"]

        if "E" in zone:
            new_w = max(360, d["w"] + dx)
        if "S" in zone:
            new_h = max(350, d["h"] + dy)
        if "W" in zone:
            new_w = max(360, d["w"] - dx)
            new_x = d["rx"] + dx
            if new_w == 360:
                new_x = d["rx"] + d["w"] - 360
        if "N" in zone:
            new_h = max(350, d["h"] - dy)
            new_y = d["ry"] + dy
            if new_h == 350:
                new_y = d["ry"] + d["h"] - 350

        self.root.geometry(f"{new_w}x{new_h}+{new_x}+{new_y}")
        return "break"

    def _on_resize_stop(self, event):
        self._resize_active = False
        self._resize_zone = ""
        self.root.config(cursor="arrow")

    # ---------- 快捷键 ----------
    def _setup_hotkey(self):
        self._unregister_hotkey()
        try:
            import keyboard
            keyboard.add_hotkey(self.current_hotkey, self._on_hotkey)
            self.hotkey_id = True
        except Exception as e:
            self.hotkey_id = None

    def _unregister_hotkey(self):
        if self.hotkey_id:
            try:
                import keyboard
                keyboard.remove_hotkey(self._on_hotkey)
            except Exception:
                pass
            self.hotkey_id = None

    def _reload_hotkey(self):
        global UI_HOTKEY
        _c, _p = _load_config()
        UI_HOTKEY = _c.get("ui", "hotkey")
        self.current_hotkey = UI_HOTKEY
        self._setup_hotkey()
        self.hotkey_btn.config(text=self.current_hotkey.upper())

    def _on_hotkey(self):
        self.root.after(0, self._toggle_recording)

    # ---------- 语音识别初始化 ----------
    def _init_speech_recognition(self):
        global RECOGNITION_ENGINE, VOSK_MODEL_PATH

        # Google STT
        try:
            import speech_recognition as sr
            self.recognizer = sr.Recognizer()
        except Exception:
            self.recognizer = None

        # Vosk 模型探测
        if not VOSK_AVAILABLE:
            if RECOGNITION_ENGINE == "vosk":
                RECOGNITION_ENGINE = "google"
                _save_config(API_BASE_URL, API_KEY, API_MODEL, UI_HOTKEY,
                             UI_AUTO_PASTE, UI_MODE, API_PROVIDER, API_PROXY,
                             recognition_engine="google", vosk_model_path="")
            return

        if not VOSK_MODEL_PATH:
            search_dirs = [
                os.path.join(_get_exe_dir(), "vosk_models"),
                os.path.join(os.path.expanduser("~"), "vosk_models"),
            ]
            for d in search_dirs:
                if not os.path.isdir(d):
                    continue
                for entry in os.listdir(d):
                    candidate = os.path.join(d, entry)
                    if os.path.isdir(candidate) and os.path.exists(
                        os.path.join(candidate, "am", "final.mdl")
                    ):
                        VOSK_MODEL_PATH = candidate
                        _save_config(API_BASE_URL, API_KEY, API_MODEL, UI_HOTKEY,
                                     UI_AUTO_PASTE, UI_MODE, API_PROVIDER, API_PROXY,
                                     recognition_engine=RECOGNITION_ENGINE,
                                     vosk_model_path=VOSK_MODEL_PATH)
                        break
                if VOSK_MODEL_PATH:
                    break

        if VOSK_MODEL_PATH and not os.path.isdir(VOSK_MODEL_PATH):
            VOSK_MODEL_PATH = ""

    # ---------- UI 布局 ----------
    def _build_ui(self):
        # --- 自定义标题栏 ---
        self.title_bar = tk.Frame(self.root, bg=C_TITLE_BG, height=32)
        self.title_bar.pack(fill=tk.X)
        self.title_bar.pack_propagate(False)

        self.title_label = tk.Label(
            self.title_bar, text="  🎙 Voice AI",
            font=FONT_TITLE, bg=C_TITLE_BG, fg=C_TEXT, anchor=tk.W
        )
        self.title_label.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.close_btn = tk.Button(
            self.title_bar, text="✕", font=("Segoe UI", 10),
            bg=C_TITLE_BG, fg=C_DIM, bd=0, padx=10,
            activebackground=C_RECORD, activeforeground="white",
            command=self.root.destroy, cursor="hand2"
        )
        self.close_btn.pack(side=tk.RIGHT)

        # --- 状态 + 音量区 ---
        status_frame = tk.Frame(self.root, bg=C_BG)
        status_frame.pack(fill=tk.X, padx=12, pady=(8, 0))

        self.status_label = tk.Label(
            status_frame, text="就绪 — 按下快捷键或点击按钮开始",
            font=FONT_UI, bg=C_BG, fg=C_DIM, anchor=tk.W
        )
        self.status_label.pack(anchor=tk.W)

        # 音量指示器
        vol_frame = tk.Frame(self.root, bg=C_BG, height=10)
        vol_frame.pack(fill=tk.X, padx=12, pady=(4, 0))
        vol_frame.pack_propagate(False)

        self.volume_canvas = tk.Canvas(
            vol_frame, height=10, bg=C_BG, bd=0,
            highlightthickness=0, highlightbackground=C_BG
        )
        self.volume_canvas.pack(fill=tk.BOTH)
        self._draw_volume(0)

        # --- 处理模式选择 ---
        mode_frame = tk.LabelFrame(
            self.root, text="处理模式", font=FONT_UI,
            bg=C_BG, fg=C_DIM,
            padx=10, pady=6
        )
        mode_frame.pack(fill=tk.X, padx=10, pady=(6, 0))

        modes = [
            ("clean", "原文清理 — 加标点、去口语、通顺表达"),
            ("translate", "翻译成英文"),
            ("email", "转换为中文商务邮件"),
            ("email_en", "转换为英文商务邮件"),
        ]
        for val, label in modes:
            rb = ttk.Radiobutton(
                mode_frame, text=label, variable=self.mode_var, value=val
            )
            rb.pack(anchor=tk.W, pady=1)

        # --- 控制栏 ---
        ctrl_frame = tk.Frame(self.root, bg=C_BG)
        ctrl_frame.pack(fill=tk.X, padx=10, pady=(6, 0))

        tk.Label(ctrl_frame, text="快捷键:", font=FONT_UI, bg=C_BG, fg=C_DIM).pack(side=tk.LEFT)

        self.hotkey_btn = tk.Button(
            ctrl_frame, text=self.current_hotkey.upper(),
            font=("Microsoft YaHei", 9, "bold"),
            bg=C_FRAME, fg=C_TEXT, bd=0, padx=8,
            activebackground=C_ACCENT, activeforeground="white",
            command=self._open_hotkey_capture, cursor="hand2"
        )
        self.hotkey_btn.pack(side=tk.LEFT, padx=(4, 8))

        self.record_btn = tk.Button(
            ctrl_frame, text="🎤 开始录音",
            font=("Microsoft YaHei", 9, "bold"),
            bg=C_ACCENT, fg="white", bd=0, padx=14, pady=3,
            activebackground="#388E3C", activeforeground="white",
            command=self._toggle_recording, cursor="hand2"
        )
        self.record_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.settings_btn = tk.Button(
            ctrl_frame, text="⚙", font=("Segoe UI", 10),
            bg=C_FRAME, fg=C_TEXT, bd=0, padx=6,
            activebackground=C_ACCENT, activeforeground="white",
            command=self._open_settings, cursor="hand2"
        )
        self.settings_btn.pack(side=tk.LEFT)

        self.auto_paste_cb = ttk.Checkbutton(
            ctrl_frame, text="自动上屏", variable=self.auto_paste_var,
            command=self._on_auto_paste_toggle
        )
        self.auto_paste_cb.pack(side=tk.RIGHT)

        ttk.Button(
            ctrl_frame, text="📋 复制结果", width=9,
            command=lambda: self._copy_polished_to_clipboard()
        ).pack(side=tk.RIGHT, padx=(0, 5))

        # --- 文本显示区 ---
        text_paned = tk.PanedWindow(
            self.root, orient=tk.VERTICAL,
            bg=C_FRAME, sashrelief=tk.RAISED, sashwidth=4, bd=0
        )
        text_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        # 识别原文
        raw_frame = tk.Frame(text_paned, bg=C_BG)
        tk.Label(raw_frame, text="识别原文", font=("Microsoft YaHei", 8),
                 bg=C_BG, fg=C_DIM, anchor=tk.W).pack(anchor=tk.W, padx=2)
        self.raw_text = tk.Text(
            raw_frame, font=FONT_TEXT, wrap=tk.WORD,
            bg=C_TEXT_BG, fg=C_TEXT, bd=0, padx=8, pady=6,
            relief=tk.FLAT, insertbackground=C_TEXT,
            highlightthickness=0
        )
        raw_scroll = ttk.Scrollbar(raw_frame, command=self.raw_text.yview)
        self.raw_text.configure(yscrollcommand=raw_scroll.set)
        self.raw_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        raw_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        text_paned.add(raw_frame, minsize=60, height=140)

        # 处理结果
        result_frame = tk.Frame(text_paned, bg=C_BG)
        tk.Label(result_frame, text="处理结果", font=("Microsoft YaHei", 8),
                 bg=C_BG, fg=C_DIM, anchor=tk.W).pack(anchor=tk.W, padx=2)
        self.polished_text = tk.Text(
            result_frame, font=FONT_TEXT, wrap=tk.WORD,
            bg=C_TEXT_BG, fg=C_TEXT, bd=0, padx=8, pady=6,
            relief=tk.FLAT, insertbackground=C_TEXT,
            highlightthickness=0
        )
        p_scroll = ttk.Scrollbar(result_frame, command=self.polished_text.yview)
        self.polished_text.configure(yscrollcommand=p_scroll.set)
        self.polished_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        p_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        text_paned.add(result_frame, minsize=60, height=140)

        # --- 底部状态栏 ---
        self.footer_label = tk.Label(
            self.root, text="", font=("Microsoft YaHei", 7),
            bg=C_BG, fg=C_DIM
        )
        self.footer_label.pack(side=tk.BOTTOM, pady=(0, 6))

    # ---------- 音量条绘制 ----------
    def _draw_volume(self, level):
        self.volume_canvas.delete("all")
        w = self.volume_canvas.winfo_width()
        if w < 10:
            w = 380
        h = 10

        # 背景
        self.volume_canvas.create_rectangle(0, 0, w, h, fill=C_FRAME, outline="")

        if level > 0:
            bar_w = int(w * level / 100)
            if level < 30:
                color = C_VOLUME_LOW
            elif level < 60:
                color = C_VOLUME_MID
            else:
                color = C_VOLUME_HIGH
            self.volume_canvas.create_rectangle(0, 0, bar_w, h, fill=color, outline="")

    # ---------- 录音 ----------
    def _toggle_recording(self):
        if not self.is_recording:
            self._start_recording()
        else:
            self._stop_recording()

    def _start_recording(self):
        self.is_recording = True
        self.record_btn.config(text="⏹ 停止录音", bg=C_RECORD,
                                activebackground="#c62828")

        # 清除上次的识别文本
        self.raw_text.delete("1.0", tk.END)
        self.raw_text.insert("1.0", "")

        if RECOGNITION_ENGINE == "vosk" and VOSK_AVAILABLE and VOSK_MODEL_PATH:
            self.status_label.config(text="🔴 正在录音 (离线)...", fg=C_RECORD)
            threading.Thread(target=self._record_with_vosk, daemon=True).start()
        else:
            if RECOGNITION_ENGINE == "vosk":
                reason = "Vosk 库未安装" if not VOSK_AVAILABLE else "模型路径未设置"
                self.queue.put(("engine_warning", f"Vosk 不可用({reason})，回退 Google"))
            if self.recognizer is None:
                self.status_label.config(text="语音识别未初始化")
                self.is_recording = False
                return
            self.status_label.config(text="🔴 正在录音...", fg=C_RECORD)
            threading.Thread(target=self._record_with_levels, daemon=True).start()

    def _stop_recording(self):
        self.is_recording = False
        self.record_btn.config(text="🎤 开始录音", bg=C_ACCENT,
                                activebackground="#388E3C")
        self._draw_volume(0)

    def _record_with_levels(self):
        import pyaudio

        CHUNK = 1024
        FORMAT = pyaudio.paInt16
        CHANNELS = 1
        RATE = 16000

        try:
            p = pyaudio.PyAudio()
            stream = p.open(format=FORMAT, channels=CHANNELS, rate=RATE,
                            input=True, frames_per_buffer=CHUNK)
        except Exception as e:
            self.queue.put(("error", f"麦克风打开失败: {e}"))
            return

        frames = []
        self.queue.put(("status", "🔴 正在录音..."))
        self.queue.put(("level", 0))

        while self.is_recording:
            try:
                data = stream.read(CHUNK, exception_on_overflow=False)
                frames.append(data)
                # 计算音量
                count = len(data) // 2
                fmt = f"{count}h"
                shorts = struct.unpack(fmt, data)
                sum_squares = sum(s * s for s in shorts)
                rms = math.sqrt(sum_squares / count) if count > 0 else 0
                level = min(100, int(rms / 800 * 100))  # 归一化
                self.queue.put(("level", level))
            except Exception:
                break

        stream.stop_stream()
        stream.close()
        p.terminate()

        self.queue.put(("level", 0))

        if len(frames) == 0:
            self.queue.put(("error", "未捕获到音频数据"))
            return

        raw_data = b"".join(frames)
        self.queue.put(("audio_raw", raw_data, RATE, 2))

    def _record_with_vosk(self):
        """Real-time streaming recognition with Vosk offline ASR."""
        import pyaudio

        CHUNK = 1024
        FORMAT = pyaudio.paInt16
        CHANNELS = 1
        RATE = 16000

        # 初始化 Vosk（在录音线程内）
        try:
            vosk_model = vosk.Model(VOSK_MODEL_PATH)
            recognizer = vosk.KaldiRecognizer(vosk_model, RATE)
            recognizer.SetWords(True)
            recognizer.SetPartialWords(True)
        except Exception as e:
            self.queue.put(("error", f"Vosk 模型加载失败: {e}"))
            return

        # 打开麦克风
        try:
            p = pyaudio.PyAudio()
            stream = p.open(format=FORMAT, channels=CHANNELS, rate=RATE,
                            input=True, frames_per_buffer=CHUNK)
        except Exception as e:
            self.queue.put(("error", f"麦克风打开失败: {e}"))
            return

        self.queue.put(("status", "🔴 正在录音 (Vosk 离线)..."))
        self.queue.put(("level", 0))

        accumulated_final = ""

        try:
            while self.is_recording:
                try:
                    data = stream.read(CHUNK, exception_on_overflow=False)
                except Exception:
                    break

                # 计算音量
                count = len(data) // 2
                fmt_str = f"{count}h"
                shorts = struct.unpack(fmt_str, data)
                sum_squares = sum(s * s for s in shorts)
                rms = math.sqrt(sum_squares / count) if count > 0 else 0
                level = min(100, int(rms / 800 * 100))
                self.queue.put(("level", level))

                # 喂给 Vosk
                if recognizer.AcceptWaveform(data):
                    final_part = json.loads(recognizer.Result())
                    text = final_part.get("text", "").strip()
                    if text:
                        accumulated_final += text
                        self.queue.put(("recognition_partial", accumulated_final))
                else:
                    partial = json.loads(recognizer.PartialResult())
                    partial_text = partial.get("partial", "").strip()
                    if partial_text:
                        display = (accumulated_final + partial_text
                                   if accumulated_final else partial_text)
                        self.queue.put(("recognition_partial", display))

            # 录音结束：获取剩余 final 结果
            final_remainder = json.loads(recognizer.FinalResult())
            remainder_text = final_remainder.get("text", "").strip()
            if remainder_text:
                accumulated_final += remainder_text

            if accumulated_final.strip():
                self.queue.put(("recognition_final", accumulated_final.strip()))
                self.queue.put(("recognition_partial", accumulated_final.strip()))
            else:
                self.queue.put(("error", "未能识别出文字"))

        finally:
            stream.stop_stream()
            stream.close()
            p.terminate()
            self.queue.put(("level", 0))

    # ---------- 队列轮询 ----------
    def _poll_queue(self):
        try:
            while True:
                msg = self.queue.get_nowait()
                msg_type = msg[0]

                if msg_type == "level":
                    self._draw_volume(msg[1])

                elif msg_type == "status":
                    self.status_label.config(text=msg[1])

                elif msg_type == "error":
                    self.status_label.config(text=f"错误: {msg[1]}", fg=C_RECORD)
                    self.root.after(2000, lambda: self.status_label.config(
                        text="就绪", fg=C_DIM))
                    self._reset_button()

                elif msg_type == "audio_raw":
                    self.status_label.config(text="⏳ 正在识别...", fg=C_VOLUME_MID)
                    threading.Thread(
                        target=self._recognize_and_process,
                        args=(msg[1], msg[2], msg[3]),
                        daemon=True
                    ).start()

                elif msg_type == "recognition_partial":
                    partial_text = msg[1]
                    self.raw_text.delete("1.0", tk.END)
                    self.raw_text.insert("1.0", partial_text)
                    if partial_text:
                        self.status_label.config(
                            text="🔴 正在录音...", fg=C_RECORD)

                elif msg_type == "recognition_final":
                    final_text = msg[1]
                    self.raw_text.delete("1.0", tk.END)
                    self.raw_text.insert("1.0", final_text)
                    self.status_label.config(
                        text="🤖 AI 处理中...", fg=C_VOLUME_MID)
                    threading.Thread(
                        target=self._ai_process_wrapper,
                        args=(final_text,),
                        daemon=True
                    ).start()

                elif msg_type == "engine_warning":
                    self.status_label.config(
                        text=f"⚠ {msg[1]}", fg=C_VOLUME_MID)
                    self.root.after(3000, lambda: self.status_label.config(
                        text="就绪 — 按下快捷键或点击按钮开始", fg=C_DIM))

                elif msg_type == "paste":
                    self._do_auto_paste(msg[1])

        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    # ---------- 识别 + AI 处理 ----------
    def _recognize_and_process(self, raw_data, sample_rate, sample_width):
        import speech_recognition as sr

        # 语音转文字
        try:
            audio = sr.AudioData(raw_data, sample_rate, sample_width)
            raw_text = self.recognizer.recognize_google(audio, language="zh-CN")
        except sr.UnknownValueError:
            self.root.after(0, lambda: self._on_recognition_error("未能识别出文字"))
            return
        except sr.RequestError as e:
            self.root.after(0, lambda: self._on_recognition_error(f"识别服务请求失败: {e}"))
            return
        except Exception as e:
            self.root.after(0, lambda: self._on_recognition_error(f"识别出错: {e}"))
            return

        self.root.after(0, lambda: self.raw_text.delete("1.0", tk.END))
        self.root.after(0, lambda: self.raw_text.insert("1.0", raw_text))
        self.root.after(0, lambda: self.status_label.config(
            text="🤖 AI 处理中...", fg=C_VOLUME_MID))

        # AI 处理
        mode = self.mode_var.get()
        polished = self._ai_process(raw_text, mode)
        do_paste = self.auto_paste_var.get()

        if polished and polished != "__ERROR_SHOWN__":
            self.root.after(0, lambda: self.polished_text.delete("1.0", tk.END))
            self.root.after(0, lambda: self.polished_text.insert("1.0", polished))
            mode_names = {"clean": "原文清理", "translate": "翻译成英文", "email": "中文商务邮件", "email_en": "英文商务邮件"}
            mode_name = mode_names.get(mode, mode)
            self.root.after(0, lambda: self.footer_label.config(
                text=f"处理模式: {mode_name} | 字数: {len(polished)}"))
            if do_paste:
                self.queue.put(("paste", polished))
            suffix = " — 已自动上屏" if do_paste else ""
            self.root.after(0, lambda: self.status_label.config(
                text=f"✅ 完成{suffix}", fg=C_ACCENT))
            self.root.after(2000, lambda: self.status_label.config(
                text="就绪 — 按下快捷键或点击按钮开始", fg=C_DIM))
        elif polished == "__ERROR_SHOWN__":
            pass  # 错误已在 _ai_process 中显示
        else:
            self.root.after(0, lambda: self.polished_text.delete("1.0", tk.END))
            self.root.after(0, lambda: self.polished_text.insert(
                "1.0", "[AI 处理失败，请检查 API 设置]"))
            self.root.after(0, lambda: self.status_label.config(
                text="❌ 处理失败", fg=C_RECORD))

        self.root.after(0, self._reset_button)

    def _on_recognition_error(self, msg):
        self.status_label.config(text=f"识别失败: {msg}", fg=C_RECORD)
        self.root.after(2000, lambda: self.status_label.config(
            text="就绪", fg=C_DIM))
        self._reset_button()

    def _ai_process_wrapper(self, raw_text):
        """Vosk 路径：文字已实时转好，直接进入 AI 处理。"""
        mode = self.mode_var.get()
        polished = self._ai_process(raw_text, mode)
        do_paste = self.auto_paste_var.get()

        if polished and polished != "__ERROR_SHOWN__":
            self.root.after(0, lambda: self.polished_text.delete("1.0", tk.END))
            self.root.after(0, lambda: self.polished_text.insert("1.0", polished))
            mode_names = {"clean": "原文清理", "translate": "翻译成英文",
                          "email": "中文商务邮件", "email_en": "英文商务邮件"}
            mode_name = mode_names.get(mode, mode)
            self.root.after(0, lambda: self.footer_label.config(
                text=f"处理模式: {mode_name} | 字数: {len(polished)}"))
            if do_paste:
                self.queue.put(("paste", polished))
            suffix = " — 已自动上屏" if do_paste else ""
            self.root.after(0, lambda: self.status_label.config(
                text=f"✅ 完成{suffix}", fg=C_ACCENT))
            self.root.after(2000, lambda: self.status_label.config(
                text="就绪 — 按下快捷键或点击按钮开始", fg=C_DIM))
        elif polished == "__ERROR_SHOWN__":
            pass  # 错误已在 _ai_process 中显示
        else:
            self.root.after(0, lambda: self.polished_text.delete("1.0", tk.END))
            self.root.after(0, lambda: self.polished_text.insert(
                "1.0", "[AI 处理失败，请检查 API 设置]"))
            self.root.after(0, lambda: self.status_label.config(
                text="❌ 处理失败", fg=C_RECORD))

        self.root.after(0, self._reset_button)

    def _get_proxy(self):
        if API_PROXY and API_PROXY.strip():
            return {"http": API_PROXY.strip(), "https": API_PROXY.strip()}
        return None

    def _detect_provider(self):
        """根据 base_url 自动识别 API 类型"""
        if API_PROVIDER == "gemini":
            return "gemini"
        if API_PROVIDER == "openai":
            return "openai"
        # auto 模式：根据 URL 自动判断
        if "generativelanguage.googleapis.com" in API_BASE_URL:
            return "gemini"
        return "openai"

    def _ai_process(self, text, mode):
        if not API_KEY:
            self.root.after(0, lambda: self.status_label.config(
                text="错误: 未配置 API Key，请点击 ⚙ 设置", fg=C_RECORD))
            return None

        prompts = {
            "clean": (
                "你是一个文本编辑助手。请将以下口语化的文本整理为通顺的书面文字："
                "添加适当的标点符号，删除语气词和重复的废话，修正语法错误，"
                "但保留原始语义和风格。只输出整理后的文本，不要加任何解释。"
            ),
            "translate": (
                "你是一个翻译助手。请将以下中文文本翻译成地道、流畅的英文。"
                "只输出英文译文，不要加任何解释或注释。"
            ),
            "email": (
                "你是一个商务助理。请将以下口语内容转换为一封正式的中文商务邮件。"
                "使用专业的称呼和结束语、礼貌得体的措辞、规范的邮件格式。"
                "保留原始内容的核心信息和意图。只输出邮件内容，不要加任何解释。"
            ),
            "email_en": (
                "你是一个商务助理。请将以下口语内容转换为一封正式的英文商务邮件。"
                "邮件正文必须全部使用英文。使用专业的英文称呼（如 Dear ...）和结束语"
                "（如 Best regards）、礼貌得体的英文措辞、规范的英文邮件格式。"
                "保留原始内容的核心信息和意图。只输出邮件内容，不要加任何解释。"
            ),
        }

        system_prompt = prompts.get(mode, prompts["clean"])
        provider = self._detect_provider()
        proxies = self._get_proxy()

        try:
            if provider == "gemini":
                return self._call_gemini_api(system_prompt, text, proxies)
            else:
                return self._call_openai_api(system_prompt, text, proxies)
        except requests.exceptions.Timeout:
            self._show_error("API 请求超时（30 秒）", f"URL: {API_BASE_URL}\n请检查网络或代理设置")
            return None
        except requests.exceptions.ConnectionError as e:
            self._show_error(f"网络连接失败", str(e))
            return None
        except requests.exceptions.HTTPError as e:
            detail = str(e)
            # 尝试提取响应体中的错误详情
            if e.response is not None:
                try:
                    detail += f"\n\n响应内容:\n{e.response.text[:500]}"
                except Exception:
                    pass
            self._show_error(f"API 返回错误", detail)
            return None
        except requests.exceptions.RequestException as e:
            self._show_error(f"API 请求异常", str(e))
            return None
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            self._show_error(f"未预期错误: {e}", tb)
            return None

    def _show_error(self, title, detail):
        """将错误信息显示在界面 + 写入 error.log"""
        import datetime
        log_path = os.path.join(_get_exe_dir(), "error.log")
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {title}\n{detail}\n{'-'*50}\n"

        # 写入日志文件
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(log_entry)
        except Exception:
            pass

        # 显示在界面：状态栏 + 结果框（方便复制）
        short_msg = title if len(title) < 60 else title[:57] + "..."
        self.root.after(0, lambda: self.status_label.config(
            text=f"❌ {short_msg}", fg=C_RECORD))
        self.root.after(0, lambda: self.polished_text.delete("1.0", tk.END))
        # 把详细错误放到结果框，用户可以滚动查看和复制
        self.root.after(0, lambda: self.polished_text.insert(
            "1.0", f"【{title}】\n\n{detail}\n\n详细信息已写入 error.log"))
        self.root.after(0, lambda: self.footer_label.config(
            text=f"日志文件: {log_path}"))

    def _call_openai_api(self, system_prompt, user_text, proxies):
        resp = requests.post(
            f"{API_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": API_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_text},
                ],
                "temperature": 0.3,
            },
            proxies=proxies,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()

    def _call_gemini_api(self, system_prompt, user_text, proxies):
        url = f"{API_BASE_URL}/v1beta/models/{API_MODEL}:generateContent"
        full_prompt = f"{system_prompt}\n\n文本内容：\n{user_text}"
        resp = requests.post(
            url,
            params={"key": API_KEY},
            headers={"Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": full_prompt}]}],
                "generationConfig": {"temperature": 0.3},
            },
            proxies=proxies,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    # ---------- 自动上屏 ----------
    def _do_auto_paste(self, text):
        try:
            old_clip = self.root.clipboard_get()
        except Exception:
            old_clip = ""

        self.root.clipboard_clear()
        self.root.clipboard_append(text)

        def _paste():
            try:
                import keyboard
                keyboard.send("ctrl+v")
            except Exception:
                pass
            if old_clip:
                def _restore():
                    self.root.clipboard_clear()
                    self.root.clipboard_append(old_clip)
                self.root.after(400, _restore)

        self.root.after(150, _paste)
        self.footer_label.config(text=self.footer_label.cget("text") + " | 已粘贴")

    def _copy_polished_to_clipboard(self):
        text = self.polished_text.get("1.0", "end-1c").strip()
        if text and text != "[AI 处理失败，请检查 API 设置]":
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.footer_label.config(text="已复制到剪贴板")

    def _on_mode_change(self, *args):
        global UI_MODE
        UI_MODE = self.mode_var.get()
        _save_config(API_BASE_URL, API_KEY, API_MODEL, UI_HOTKEY,
                     UI_AUTO_PASTE, UI_MODE, API_PROVIDER, API_PROXY,
                     RECOGNITION_ENGINE, VOSK_MODEL_PATH)

    def _on_auto_paste_toggle(self):
        global UI_AUTO_PASTE
        UI_AUTO_PASTE = self.auto_paste_var.get()
        _save_config(API_BASE_URL, API_KEY, API_MODEL, UI_HOTKEY,
                     UI_AUTO_PASTE, UI_MODE, API_PROVIDER, API_PROXY,
                     RECOGNITION_ENGINE, VOSK_MODEL_PATH)

    # ---------- 主题应用 (原地遍历更新, 不销毁重建) ----------
    def _apply_theme(self, colors):
        # 先保存旧颜色（用于控件匹配），再更新全局变量
        global C_BG, C_TITLE_BG, C_FRAME, C_TEXT, C_ACCENT, C_RECORD, C_DIM, C_TEXT_BG
        global C_VOLUME_LOW, C_VOLUME_HIGH

        old = {
            "bg": C_BG, "title_bg": C_TITLE_BG, "frame": C_FRAME,
            "text": C_TEXT, "accent": C_ACCENT, "record": C_RECORD,
            "dim": C_DIM, "text_bg": C_TEXT_BG,
        }
        new = {
            "bg": colors["bg"], "title_bg": colors["title_bg"],
            "frame": colors["frame"], "text": colors["text"],
            "accent": colors["accent"], "record": colors["record"],
            "dim": colors["dim"], "text_bg": colors["text_bg"],
        }

        # 更新模块级全局变量
        C_BG = new["bg"]; C_TITLE_BG = new["title_bg"]; C_FRAME = new["frame"]
        C_TEXT = new["text"]; C_ACCENT = new["accent"]; C_RECORD = new["record"]
        C_DIM = new["dim"]; C_TEXT_BG = new["text_bg"]
        C_VOLUME_LOW = new["accent"]; C_VOLUME_HIGH = new["record"]

        # 保存旧颜色供下次使用
        self._old_colors = old

        def _update(widget):
            cls = widget.winfo_class()
            try:
                cur_bg = str(widget.cget("bg"))
            except Exception:
                cur_bg = ""
            try:
                cur_fg = str(widget.cget("fg") or "")
            except Exception:
                cur_fg = ""

            cfg = {}
            # 背景色匹配
            for key in ("title_bg", "frame", "text_bg", "record", "accent", "bg"):
                if cur_bg == old.get(key, ""):
                    cfg["bg"] = new[key]
                    break

            # 前景色匹配
            for key in ("dim", "text"):
                if cur_fg == old.get(key, ""):
                    cfg["fg"] = new[key]
                    break

            # activebackground
            try:
                cur_ab = str(widget.cget("activebackground"))
                for key in ("accent", "record"):
                    if cur_ab == old.get(key, ""):
                        cfg["activebackground"] = new[key]
                        break
            except Exception:
                pass

            # Text insertbackground
            if cls == "Text":
                try:
                    if str(widget.cget("insertbackground")) == old.get("text", ""):
                        cfg["insertbackground"] = new["text"]
                except Exception:
                    pass

            if cfg:
                try:
                    widget.configure(**cfg)
                except tk.TclError:
                    pass

            for child in widget.winfo_children():
                _update(child)

        _update(self.root)
        self.root.configure(bg=new["bg"])
        self._draw_volume(0)

    # ---------- 设置对话框 ----------
    def _open_settings(self):
        SettingsDialog(self.root, self._apply_theme)

    def _open_hotkey_capture(self):
        dlg = HotkeyCaptureDialog(self.root)
        self.root.wait_window(dlg.win)
        if dlg.result:
            global UI_HOTKEY
            UI_HOTKEY = dlg.result
            _save_config(API_BASE_URL, API_KEY, API_MODEL, UI_HOTKEY,
                         UI_AUTO_PASTE, UI_MODE, API_PROVIDER, API_PROXY,
                         RECOGNITION_ENGINE, VOSK_MODEL_PATH)
            self._reload_hotkey()

    # ---------- 工具方法 ----------
    def _reset_button(self):
        def _reset():
            if not self.is_recording:
                self.record_btn.config(text="🎤 开始录音", bg=C_ACCENT,
                                        activebackground="#388E3C")
        self.root.after(300, _reset)

    def log(self, msg):
        pass  # 浮动窗口不显示日志面板


if __name__ == "__main__":
    root = tk.Tk()
    app = VoiceAIApp(root)
    root.mainloop()
