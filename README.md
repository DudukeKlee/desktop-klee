# desktop-klee · 可莉桌宠

[![CI](https://github.com/DudukeKlee/desktop-klee/actions/workflows/ci.yml/badge.svg)](https://github.com/DudukeKlee/desktop-klee/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/DudukeKlee/desktop-klee?display_name=tag)](https://github.com/DudukeKlee/desktop-klee/releases)

> **English overview** — `desktop-klee` is a Windows-first, local-first desktop-pet and desktop-agent architecture example. It combines a hand-written sprite animation state machine, persistent affection/hunger state, desktop-file interaction, and an OpenAI-compatible streaming chat layer. The provider and character assets are replaceable, so the code can be adapted beyond the bundled Klee demo.

> Repo: <https://github.com/DudukeKlee/desktop-klee>

一个跑在 Windows 桌面上的**像素桌宠 demo**：透明置顶窗口里的可莉会走路、发呆、看你放到桌面上的"食物"文本、饿了自己走过去吃、闲了转圈发呆，双击她还能用 LLM 聊天，聊天口吻会随好感度在**六个档位**间切换。

![sprite preview](assets/sprites/processed/idle.png)

*The image above is a bundled sprite preview, not a full desktop screenshot. A runtime screenshot will be added after a reproducible Windows capture workflow is available.*

Python 3.10+ / PyQt6。项目 demo 展示为主，功能覆盖：像素动画系统 · 好感度 & 饱食度数值 · 桌面文件觅食 · LLM 品尝 & 分级对话 · 传送 / 走路两档移动。

---

## 功能一览

**动画层**
- 像素动画基于 sprite sheet 手写驱动，每张 8 帧、192×208 单元格
- 待机三档：`idle`（呼吸微动）/ `idle_turn`（转一圈）/ `idle_look`（左右张望），每 30 秒 50% 概率触发一次特殊待机
- 行走：`run_right` / `run_left`（镜像）
- 进食：`eat` 8 帧 —— 拿烤鱼、吃两口、闭眼笑
- 消失 / 出现：跳进洞 / 从洞钻出（远距离觅食时用于"传送"）

**数值层**
- 好感度 affection：范围 `[-10, 100]`，初值 50
- 饱食度 hunger：范围 `[0, 100]`，初值 100，默认 30 秒 -1
- 阈值：<60 觅食、≥90 停止、<40 首次扣一次好感、<20 首次再扣一次、成功觅食周期 +1 好感

**觅食**
- 判定："`.txt` + 文件名含 `食物` + <2KB"，扫描默认桌面（自动兼容 OneDrive 重定向）
- 走 or 传送：目标 > 主屏宽 × 30% 就用消失/出现，否则走过去
- 一次觅食周期只让 LLM 品尝**第一个非空文件**，其余非空文件裸 +20 饱食度、空文件 +10
- 吃掉的文件移到项目内 `data/trash/`（不是系统回收站）

**LLM 对话 & 分级 prompt**
- OpenAI 兼容流式接口，聊天上下文保留最近 20 条
- 用户消息末尾自动拼当前好感度 `{"affection": N}`
- 回复格式：对话正文 + 分隔符 `---+++---` + 变化 JSON `{"affection": N}`；变化硬钳到 `[-2, +2]`
- 六档 system prompt 按当前好感度切换：hostile / cold / neutral / friendly / warm / adoring，越低越冷淡越高越黏人

**LLM 食物点评**
- 只截前 40 字符发给 LLM，返回 hunger buff（[-10,+5] 叠在基础 +20 上）+ affection Δ（[-2,+2]）+ 一句品尝
- 可通过配置 `file_eater.enable_judge` 关掉，此时所有非空 = 裸 +20

---

## 快速开始

### 1. Clone & 装依赖

```bash
git clone https://github.com/DudukeKlee/desktop-klee.git
cd desktop-klee
python -m venv .venv
.venv/Scripts/activate    # Windows；bash 里用 source .venv/Scripts/activate
pip install -r requirements.txt
```

> ⚠️ PyQt6 在某些老 Windows 上（VC++ 运行时较旧）最新版会加载失败。如果启动时 `PyQt6` 导入报 DLL 错，把版本钉到 6.6.1：`pip install PyQt6==6.6.1 PyQt6-Qt6==6.6.1`

### 2. 配置 API

复制 `config/settings.example.json` 到 `config/settings.json`（首次运行也会自动 fallback 到 example），填入你的 OpenAI 兼容 endpoint：

```json
{
  "ai": {
    "base_url": "https://api.openai.com/v1",
    "api_key": "sk-your-key-here",
    "model": "gpt-4o-mini"
  }
}
```

如果没配 API key，桌宠依然能跑（走路、动画、觅食、饥饿系统都是本地逻辑），只是双击聊天会提示未配置、食物 LLM 品尝也会退化为基础 +20 无 buff。

> 安全边界、桌面文件读取范围、LLM 输入限制和 `data/trash/` 行为见 [SECURITY.md](SECURITY.md)。

### 3. 启动

- 双击 `启动可莉.bat`（静默）
- 或 `启动可莉-调试.bat`（带控制台看日志）
- 或命令行：`.venv/Scripts/python.exe main.py`

启动后可莉出现在屏幕底部中央，左键拖动、双击聊天、右键有菜单（觅食 / 设置 / 测试动画）。

---

## 项目结构

```
main.py                          # 入口，只是 import src.app.run()
src/
  app.py                         # QApplication 引导
  pet_window.py                  # 主窗口 + 拖拽 + 右键菜单 + 动画状态机
  animation/
    animation_data.py            # 各动画的帧数 / fps / loop 参数
    animator.py                  # QTimer 帧推进器
    sprite_sheet.py              # 单张 spritesheet 切帧
  behavior/
    feeding.py                   # 饥饿衰减 / 觅食 / 惩罚 / 奖励闭环
  chat/
    chat_bubble.py               # ChatController：协调气泡+输入窗+worker
    speech_bubble.py             # 头顶气泡
    chat_input.py                # 独立可拖拽输入窗
    llm_client.py                # 后台线程调 OpenAI 兼容流式接口
    response_parser.py           # 解析 ---+++--- 后的 JSON
    prompts.py                   # 六档分级 system prompt
  systems/
    stats.py                     # PetStats：affection / hunger + 持久化
    file_eater.py                # .txt+"食物"+<2KB 判定 + 送到 data/trash/
    food_judge.py                # 后台线程调 LLM 品尝食物
    desktop_icons.py             # ctypes 读 Explorer 桌面图标真实坐标
  ui/
    settings_dialog.py           # 右键"设置⚙️"
    stats_panel.py               # 锚定角色右上角的好感度/饱食度面板
  utils/
    config.py                    # settings.example.json 合并 settings.json
    paths.py                     # 项目路径解析（打包/开发模式兼容）
config/
  settings.example.json          # 默认配置模板（提交进仓库）
  settings.json                  # 你的实际配置（gitignore，含真 API key）
assets/sprites/
  generated/base.png             # 生成 sprite 时用的角色 canonical 参考
  processed/                     # 处理后可直接加载的 8 帧 sprite sheet
data/                            # 运行时数据（gitignore）
  stats.json                     # 好感度/饱食度持久化
  trash/                         # 项目内"废纸篓"：桌宠吃掉的文件都在这
tools/
  generate_ai_sprites.py         # 用图像模型生成新 sprite（需 LUMINAI_API_KEY）
  process_sprites.py             # 把生成的 chroma-key strip 处理成 processed/
```

---

## 配置项

`config/settings.example.json` 是模板，`config/settings.json` 是用户配置（不进 git）。所有字段都可以在 `settings.example.json` 的对应 key 里加，程序 deep-merge。

| 字段 | 默认 | 说明 |
|---|---|---|
| `ai.base_url` | `https://api.openai.com/v1` | OpenAI 兼容 endpoint |
| `ai.api_key` | `sk-your-key-here` | 你的 key，别提交进 git |
| `ai.model` | `gpt-4o-mini` | 使用的模型 ID |
| `ai.system_prompt` | fallback 底稿 | 未提供 `system_prompts.<tier>` 时的回退 |
| `ai.system_prompts.<tier>` | 无 | 六档 prompt 覆写；tier ∈ `hostile/cold/neutral/friendly/warm/adoring` |
| `pet.wander` | true | 是否随机游走 |
| `pet.walk_speed` | 2 | 走路像素/tick |
| `pet.sprite_scale` | 1 | 精灵显示倍率 |
| `pet.special_idle_interval_ms` | 30000 | 特殊待机抛硬币间隔 |
| `file_eater.enabled` | true | 觅食+饥饿系统总开关 |
| `file_eater.forage_threshold` | 60 | 饱食度低于此值触发觅食 |
| `file_eater.eat_until` | 90 | 吃到此饱食度就停 |
| `file_eater.decay_interval_ms` | 30000 | 饱食度衰减间隔 |
| `file_eater.decay_amount` | 1 | 每次衰减量 |
| `file_eater.low_hunger_penalty` | 2 | <40 / <20 各扣一次的好感量 |
| `file_eater.forage_reward` | 1 | 一次完整觅食成功的好感奖励 |
| `file_eater.teleport_ratio` | 0.30 | 主屏宽的多少倍以上算"远"，用传送 |
| `file_eater.enable_judge` | true | 是否用 LLM 品尝食物 |
| `file_eater.scan_paths` | `[]` | 空则默认扫桌面（含 OneDrive） |

---

## 自定义你自己的桌宠

**换角色 prompt**：编辑 `src/chat/prompts.py`，改 `_KLEE_BASE` 和 `_DEFAULTS` 的六档。或者在 `settings.json` 的 `ai.system_prompts` 里为任一档单独覆写。

**换 sprite**：
1. 把新角色的参考图放到 `assets/sprites/generated/base.png`（1 张站立像素图即可）
2. 编辑 `tools/generate_ai_sprites.py` 顶部的 `PET_NOTES` 改角色外观描述
3. `LUMINAI_API_KEY=sk-xxx python tools/generate_ai_sprites.py`（生成全部动画 strip）
4. `python tools/process_sprites.py`（把 chroma-key strip 切成 processed/ 单帧）

生成脚本目前对接的是 luminai.cc 的 gpt-image-2；换成任何 OpenAI 图像兼容 endpoint 都行，改 `BASE_URL` / `MODEL` 即可。

**换数值 / 阈值**：改 `config/settings.json` 的 `file_eater.*`（热重载，不用重启）。

---

## 已知局限

- **桌面图标坐标依赖 Explorer**：新建文件后要 1~2 秒才刷新出图标；受 Windows"自动排列 / 对齐网格"、多显示器、OneDrive 重定向影响。找不到时降级为原地吃。
- **传送 sprite 缺失时无动画**：如果没有 disappear/appear sprite，远距离觅食会静默瞬移。
- **好感度分界"特殊事件"= prompt 切档**：demo 目标里提到过额外事件（音效 / 主动搭话），当前只做了 prompt 切换。想扩展的话 `stats.changed` 是挂点。
- **系统托盘图标 TODO**。

---

## 许可

代码：MIT，见 [LICENSE](LICENSE)。

素材（`assets/sprites/`）里的可莉像素图是用图像模型生成的《原神》同人素材（角色 © miHoYo/HoYoverse），**不在 MIT 覆盖范围内**。要 fork 做别的用途，请把 sprite 替换成你自己的美术资源。

## 参与维护

- 开发环境、测试命令和 Pull Request 约定见 [CONTRIBUTING.md](CONTRIBUTING.md)。
- 近期计划见 [ROADMAP.md](ROADMAP.md)。
- 公开指标基线和记录方法见 [METRICS.md](METRICS.md)。
- 版本变更见 [CHANGELOG.md](CHANGELOG.md)。

---

## 致谢

- Character reference — Klee (Genshin Impact, © miHoYo/HoYoverse)
- Sprite generation prompt scaffolding inspired by an earlier `hatch-pet` experiment
