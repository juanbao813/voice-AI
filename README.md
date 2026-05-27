# Voice AI v3.0 — 悬浮语音输入 + AI 处理

精致悬浮小窗 · 全局快捷键 · 实时音量指示 · 多种 AI 处理模式 · 多平台 API 支持

---

## 功能

- **无边框悬浮窗**：始终置顶，可拖拽移动，支持边缘拖拽调整大小
- **实时音量指示**：绿/黄/红渐变音量条，录音状态一目了然
- **语音识别**：Google 语音识别，支持中文
- **4 种 AI 处理模式**：
  - 原文清理 — 加标点、去语气词、整理通顺文字
  - 翻译成英文 — 翻译为地道英文
  - 中文商务邮件 — 口语转正式中文商务邮件
  - 英文商务邮件 — 口语转正式英文商务邮件
- **全局快捷键**：自定义快捷键开始/停止录音（默认 F10）
- **自动上屏**：处理完成后自动粘贴到当前激活窗口
- **多平台 API 支持**：
  - OpenAI 兼容接口（OpenAI / DeepSeek / Groq 等）
  - Google Gemini API（免费额度）
- **代理支持**：可配置 HTTP 代理，方便国内用户访问
- **5 种主题配色**：暗夜 / 深海蓝 / 墨绿 / 简约白 / 薰衣草，支持实时预览
- **错误日志**：API 调用错误自动写入 `error.log`，并在界面显示详情

---

## 使用方法

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API

启动后点击右侧 **⚙** 按钮打开设置：

| 设置项 | 说明 |
|--------|------|
| 提供商 | `自动检测` / `OpenAI 兼容` / `Gemini` |
| Base URL | API 地址，如 `https://api.openai.com/v1` |
| API Key | 你的 API Key |
| Model | 模型名称，如 `gpt-4o-mini` / `deepseek-chat` / `gemini-2.0-flash` |
| 代理 | HTTP 代理地址，如 `http://127.0.0.1:7890` |

**获取 API Key：**

| 平台 | 地址 | 说明 |
|------|------|------|
| OpenAI | https://platform.openai.com/api-keys | 需付费 |
| DeepSeek | https://platform.deepseek.com | 价格低，国内可直接访问 |
| Gemini | https://aistudio.google.com/apikey | 有免费额度 |
| Groq | https://console.groq.com | 免费额度，速度快 |

### 3. 开始使用

1. 运行 `python voice_ai.py`（或双击打包好的 `voice_ai.exe`）
2. 选择处理模式：原文清理 / 翻译成英文 / 中文商务邮件 / 英文商务邮件
3. **按下快捷键 F10**（或自定义快捷键）或点击 🎤 按钮开始录音
4. 对着麦克风说话，再按一次快捷键停止
5. 等待识别和 AI 处理 → 结果显示在下方文本框
6. 勾选「自动上屏」可将结果自动粘贴到光标所在处

### 4. 自定义快捷键

1. 点击初始面板上的快捷键按钮或设置中的快捷键标签
2. 在弹出的对话框中按下你想要的组合键（如 `ctrl+shift+a`）
3. 点击保存

### 5. 自定义主题

1. 点击 ⚙ 打开设置 → **主题** 标签
2. 选择预设主题，点击「预览」查看效果
3. 也可手动调整各颜色项，预览满意后点击「确定」
4. 主题配色会自动保存到配置文件

---

## 界面布局

```
┌─────────────────────────────────┐
│  🎙 Voice AI              ✕   │  ← 可拖拽标题栏
│                                 │
│  就绪 — 按下快捷键或按钮开始    │
│  ████████░░░░░░░░░░░░░  ←音量  │  ← 实时音量指示
│                                 │
│  ┌ 处理模式 ────────────────┐  │
│  │ ○ 原文清理               │  │
│  │ ○ 翻译成英文             │  │
│  │ ● 中文商务邮件           │  │
│  │ ○ 英文商务邮件           │  │
│  └──────────────────────────┘  │
│                                 │
│  快捷键: [F10] [🎤开始] [⚙]  │
│                        ☐自动上屏│
│                                 │
│  ┌ 识别原文 ────────────────┐  │
│  │ 今天开会讨论一下Q2预算…  │  │
│  └──────────────────────────┘  │
│  ┌ 处理结果 ────────────────┐  │
│  │ Dear colleagues...       │  │
│  └──────────────────────────┘  │
│  处理模式: 商务邮件 | 字数: 85 │
└─────────────────────────────────┘
```

---

## 配置文件

也可直接编辑 `voice_ai.py` 同目录下的 `voice_ai_config.txt`：

```ini
[api]
provider = auto
base_url = https://api.openai.com/v1
api_key = your-key-here
model = gpt-4o-mini
proxy =

[ui]
hotkey = f10
auto_paste = 0
mode = clean

[theme]
preset = 暗夜
bg = #2d2d2d
title_bg = #1e1e1e
frame = #3d3d3d
text = #e0e0e0
accent = #4CAF50
record = #f44336
dim = #888888
text_bg = #252525
```

---

## 支持的 API 地址示例

| 平台 | Base URL |
|------|----------|
| OpenAI | `https://api.openai.com/v1` |
| DeepSeek | `https://api.deepseek.com/v1` |
| Gemini | `https://generativelanguage.googleapis.com` |
| Groq | `https://api.groq.com/openai/v1` |
| 其他兼容接口 | 各平台的 `/v1` 地址 |

---

## 打包为 EXE

```bash
pyinstaller --onefile --windowed --hidden-import=requests --hidden-import=pyaudio --hidden-import=speech_recognition --hidden-import=keyboard voice_ai.py
```

打包后的 exe 在 `dist/` 目录，约 52MB。

---

## 故障排查

- **语音识别失败**：检查网络连接（依赖 Google 服务），确保麦克风正常
- **API 调用失败**：查看同目录下的 `error.log` 文件获取详细错误信息
- **快捷键无响应**：以管理员身份运行（全局热键需要管理员权限）
- **自动上屏无效**：以管理员身份运行
- **Gemini API 报错**：检查 API Key 是否正确，Base URL 是否设置为 `https://generativelanguage.googleapis.com`

---

## 依赖

- Python 3.8+
- tkinter（Python 自带）
- speech_recognition >= 3.10.0
- pyaudio >= 0.2.11
- requests >= 2.31.0
- keyboard >= 0.13.5

---

## 版本

- 版本：3.0
- 许可证：MIT
