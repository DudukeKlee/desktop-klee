# 可莉桌宠 开发进度

Windows 像素桌面宠物，角色《原神》可莉。Python 3.10+ / PyQt6。
入口 `main.py` → `src/app.py`。运行：双击 `启动可莉.bat`（静默）或 `启动可莉-调试.bat`（带控制台看日志）。

## 已完成

### Phase 1 — 窗口 + 动画 + 交互
- `src/pet_window.py`：透明无边框置顶窗口、拖拽、右键菜单。
- 动画系统 `src/animation/`：QTimer 驱动，支持一次性动画 + `repeat` 多次播放。
- AI 生成的可莉像素 sprite：idle / run_right / run_left / eat / appear / disappear，在 `assets/sprites/processed/`。
- 随机待机/走动可由 `pet.wander` 配置开关（默认 true，可热重载）。

### Phase 2 — 聊天 + LLM
- 三段式 UI：`speech_bubble.py`(头顶气泡) + `chat_input.py`(独立输入窗) + `chat_bubble.py`(ChatController 协调)。
- `llm_client.py`：OpenAI 兼容流式客户端，跑在 QThread。
- `response_parser.py`：解析 demo 分隔符 `---+++---`，之后接 JSON `{"affection": N}`。
- 双击宠物打开聊天。

### 设置界面
- `src/ui/settings_dialog.py`：右键"设置⚙️"，AI 配置 + 宠物行为两个标签页，保存后热重载不用重启。
- 配置：`config/settings.json`（用户）合并 `settings.example.json`（模板默认）。打包后写 `%APPDATA%/LLMPet`。

### Phase 3 — 吃文件 + 好感度 + 饥饿值（demo 目标对齐版）
数值系统 / 觅食 / 走过去吃 详见下方"Phase 3 详情"。

## Phase 3 详情（demo 目标对齐版）

**数值系统** `src/systems/stats.py` `PetStats`
- 好感度 affection：初始 **50**，范围 **[-10, 100]**。
- 饱食度 hunger：初始 100（100=饱，0=饿），范围 [0, 100]。
- 持久化到 `data/stats.json`。

**数值面板** `src/ui/stats_panel.py` — 好感度 / 饱食度 精确数值，锚定角色右上角。

**可吃文件判定** `src/systems/file_eater.py`
- `.txt` + 文件名含"食物" + <2KB。`scan_paths` 空则默认扫桌面（含 OneDrive 重定向）。
- `consume()` 走**项目内废纸篓** `data/trash/`（不是系统回收站），同名冲突自动加时间戳后缀。

**LLM 品尝判定** `src/systems/food_judge.py` `FoodJudgeWorker`
- 由 `file_eater.enable_judge`(默认 true) 开关；关闭时所有非空文件走"基础 +20 无 buff 无点评"。
- **只截取内容前 40 个字符**发给 LLM。
- 返回 JSON `{hunger, affection, comment}`：hunger 是**基础 +20 之上的额外加成**，范围 [-10, +5]；affection ∈ [-2, +2]。

**行为大脑** `src/behavior/feeding.py` `FeedingController`
- 饱食衰减：`decay_interval_ms`(默认 1s) / `decay_amount`(默认 1)。
- 觅食触发：hunger < `forage_threshold`(60)；吃到 hunger ≥ `eat_until`(90) 停止。
- 低饱食度扣感（单次判定，恢复后可再次触发）：
  - hunger 首次跌到 <40：-`low_hunger_penalty`(2) 好感
  - hunger 首次跌到 <20：再 -`low_hunger_penalty`(2) 好感
- 觅食成功奖励：一次"从 <60 吃到 ≥90"的周期结束时 +`forage_reward`(1) 好感。
- **一顿只调一次 LLM**：一个觅食周期内，只有**第一个非空文件**触发 `FoodJudgeWorker`；其余非空文件裸 +20 饱食度无 buff；空文件仍 +10。
- 吃文件期间暂停饱食衰减。

**走过去/传送吃** `src/pet_window.py` + `src/systems/desktop_icons.py`
- `desktop_icons.locate(文件名)` 返回真实屏幕坐标（ctypes 读 Explorer ListView）。
- **近距离走过去**（`pet_window.walk_to`）；**远距离传送**（`pet_window.teleport_to`：disappear → 瞬移 → appear）。
- 阈值：`teleport_ratio`(默认 0.30) × 主屏宽度。
- 觅食周期结束按同样规则走回 / 传送回"家"。
- 传送 sprite 缺失时降级为瞬移不带动画。

**分隔符 & 拼接 JSON** `src/chat/response_parser.py` `src/chat/chat_bubble.py`
- 分隔符 **硬切** `---+++---`（旧 `---` 已不识别）。
- 用户消息末尾自动拼接 `{"affection": <当前好感度>}` 一行发给 AI。
- AI 回复的好感度变化 **硬钳到 [-2, +2]**。
- 上下文窗口 **20 条**（`MAX_HISTORY_MESSAGES = 20`）。

**六段分级 prompt** `src/chat/prompts.py`
- 按当前好感度选 system prompt：hostile(<0) / cold(<20) / neutral(<40) / friendly(<60) / warm(<80) / adoring(≥80)。
- 内建默认从冷淡到亲哥/亲姐撒娇渐变。
- 支持配置覆写：`config/settings.json` → `ai.system_prompts.<tier>`。
- 兜底回退到 `ai.system_prompt`。

**待机行为** `src/pet_window.py`
- 待机中每 `special_idle_interval_ms`(默认 30s) **50% 概率**触发一次特殊待机（`idle_turn` 或 `idle_look`）。
- 特殊待机为 non-loop 一次性动画，播完自动回 `idle`。
- 走 / 吃 / 传送 期间不会触发。
- **注意**：`idle_turn` / `idle_look` sprite 素材尚未生成，缺失时代码自动跳过（无副作用）。

## 配置项（config/settings.json）
```
pet.wander                          随机走动开关
pet.special_idle_interval_ms        特殊待机抛硬币间隔，默认 30000
file_eater.enabled                  Phase 3 总开关
file_eater.forage_threshold         觅食触发阈值，默认 60
file_eater.eat_until                觅食结束阈值，默认 90
file_eater.decay_amount             每次衰减量，默认 1
file_eater.decay_interval_ms        衰减间隔，默认 1000
file_eater.forage_interval_ms       觅食重试间隔，默认 30000
file_eater.low_hunger_penalty       跌到 <40 / <20 各扣一次的好感量，默认 2
file_eater.forage_reward            一次完整觅食成功的好感奖励，默认 1
file_eater.teleport_ratio           大于主屏宽 * 此比例即传送而非走过去，默认 0.30
file_eater.enable_judge             是否启用 LLM 品尝判定，默认 true；关掉后所有非空 +20 无 buff
ai.system_prompts.<tier>            六档 prompt 覆写；tier ∈ hostile/cold/neutral/friendly/warm/adoring
```

## 环境（重要）
- `.venv` 之前坏了（底层 Python 3.10 被删）。已用 conda Python 3.13.9 重建。
- **PyQt6 必须钉 6.6.1**：最新版 6.11 在这台机器 DLL 加载失败（VC++ 运行时太旧）。
  `requirements.txt` 没锁版本，重装依赖务必手动 `pip install PyQt6==6.6.1 PyQt6-Qt6==6.6.1`。
- 从 conda 已激活的终端跑会被 conda 的 Qt6 DLL 干扰；双击 bat / 干净环境启动不受影响。
  命令行冒烟测试要先剔掉 conda：
  `PATH=$(echo "$PATH"|tr ':' '\n'|grep -vi conda|paste -sd:) timeout 6 .venv/Scripts/python.exe main.py`
  （exit 124 = 正常超时 = 启动成功）。

## 下一步 / 待办

**素材层**
- 补 `wave` / `jump` sprite（response_parser 已支持解析，缺失时回退 idle）。

**行为层可选**
- Phase 1 漏的系统托盘图标。
- 好感度分界事件（0/20/40/60/80/100 触达时切 prompt 已实现；若要加音效/特殊动画等，`stats.changed` 是挂点）。

**真机验证**
- 建 `xxx食物.txt` 到桌面（<2KB），等饱食度降到 60 触发觅食，看走路 / 传送手感是否顺。
- LLM 分隔符切到 `---+++---` 后聊天回路是否稳定。

## 已知局限
- 走到文件位置依赖桌面图标坐标：新建文件后桌面要 1~2 秒刷新出图标才找得到；受"自动排列/对齐网格"、多显示器、OneDrive 重定向影响。找不到时退化为原地吃。
- 好感度分界"特殊事件"当前实现 = **prompt 切档**（demo 目标原文只写"待补充"，暂按此落地；若要加音效/特殊动画/主动搭话，`stats.changed` 是挂点）。
