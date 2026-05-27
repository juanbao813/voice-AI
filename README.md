# Voice AI v4.0 — 悬浮语音输入 + AI 处理

精致悬浮小窗 · 全局快捷键 · 实时流式语音识别 · 多种 AI 处理模式 · 多平台 API 支持

---

## 功能

- **无边框悬浮窗**：始终置顶，可拖拽移动，支持边缘拖拽调整大小
- **实时流式语音识别**：边说边转文字（Vosk 离线引擎），文字逐字浮现在界面上
- **实时音量指示**：绿/黄/红渐变音量条，录音状态一目了然
- **双引擎切换**：
  - **Vosk**（推荐）：离线识别，免费，流式实时出字，无需网络
  - **Google**（备用）：在线识别，需联网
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

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 下载 Vosk 语音模型（推荐，离线流式识别）

启动程序后，点击 ⚙ 设置 → **语音识别** 标签 → 点击「下载中文模型」按钮，程序会自动下载并解压模型（约 42MB）。

也可以手动下载：从 https://alphacephei.com/vosk/models 下载 `vosk-model-small-cn-0.22.zip`，解压后在设置中指定模型路径。

### 3. 配置 API

点击 ⚙ 设置 → **API 设置** 标签：

| 设置项 | 说明 |
|--------|------|
| API 类型 | `自动检测` / `OpenAI 兼容` / `Gemini` |
| Base URL | API 地址 |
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

### 4. 开始使用

1. 运行 `python voice_ai.py`（或双击打包好的 `voice_ai.exe`）
2. 选择处理模式
3. **按下快捷键 F10** 或点击 🎤 按钮开始录音，**边说话边看到文字实时出现**
4. 再次按快捷键停止录音，AI 立即开始处理（无需等待转文字）
5. 勾选「自动上屏」可将结果自动粘贴到光标所在处

---

## Vosk 离线识别 vs Google 在线识别

| 特性 | Vosk | Google |
|------|------|--------|
| 网络 | 不需要 | 需要 |
| 费用 | 免费 | 免费（有频率限制） |
| 流式实时出字 | ✅ 支持 | ❌ 需录音完再识别 |
| 延迟 | 低 | 高 |
| 安装 | 需下载模型（42MB） | 无需额外配置 |

在设置 → **语音识别** 标签中可随时切换引擎。如果 Vosk 不可用，程序会自动回退到 Google。

---

## 自定义快捷键

1. 点击初始面板上的快捷键按钮
2. 在弹出的对话框中按下你想要的组合键（如 `ctrl+shift+a`）
3. 保存

---

## 自定义主题

1. 点击 ⚙ 打开设置 → **主题** 标签
2. 选择预设主题，点击「预览」查看效果
3. 也可手动调整各颜色项

---

## 界面布局

```
┌─────────────────────────────────┐
│  🎙 Voice AI              ✕   │  ← 可拖拽标题栏
│                                 │
│  🔴 正在录音 (离线)...           │
│  ████████████░░░░░░░░░  ←音量  │  ← 实时音量指示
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
│  ┌ 识别原文（实时更新）─────┐  │
│  │ 今天开会讨论一下Q2预算…  │  │  ← 边录边出字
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

[recognition]
engine = vosk
vosk_model_path = C:\path\to\vosk-model-small-cn-0.22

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

## API 地址示例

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
pyinstaller --onefile --windowed \
  --hidden-import=requests --hidden-import=pyaudio \
  --hidden-import=speech_recognition --hidden-import=keyboard \
  --hidden-import=vosk \
  voice_ai.py
```

> 注意：Vosk 模型文件（~42MB）不会被打包进 EXE，需作为外部数据放置在 exe 同目录的 `vosk_models/` 下。

---

## 故障排查

- **语音识别失败**：检查麦克风是否正常；若使用 Google 引擎需联网
- **Vosk 不可用**：确认已安装 `pip install vosk`，且模型路径设置正确（模型目录下应有 `am/final.mdl`）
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
- vosk >= 0.3.45

---

## 版本

- 版本：4.0
- 许可证：MIT
