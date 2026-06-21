# 可莉桌宠 开发进度

Windows 像素桌面宠物，角色《原神》可莉。Python 3.10+ / PyQt6。
入口 `main.py` → `src/app.py`。运行：双击 `启动可莉.bat`（静默）或 `启动可莉-调试.bat`（带控制台看日志）。

## 已完成

### Phase 1 — 窗口 + 动画 + 交互
- `src/pet_window.py`：透明无边框置顶窗口、拖拽、右键菜单。
- 动画系统 `src/animation/`：QTimer 驱动，支持一次性动画 + `repeat` 多次播放。
- AI 生成的可莉像素 sprite：idle / run_right / run_left(镜像) / eat，在 `assets/sprites/processed/`。
- 随机待机/走动可由 `pet.wander` 配置开关（默认 true，可热重载）。

### Phase 2 — 聊天 + LLM
- 三段式 UI：`speech_bubble.py`(头顶气泡) + `chat_input.py`(独立输入窗) + `chat_bubble.py`(ChatController 协调)。
- `llm_client.py`：OpenAI 兼容流式客户端，跑在 QThread。
- `response_parser.py`：解析 `对话\n---\n[emotion][action][affection±N]`。
- 双击宠物打开聊天。

### 设置界面
- `src/ui/settings_dialog.py`：右键"设置⚙️"，AI 配置 + 宠物行为两个标签页，保存后热重载不用重启。
- 配置：`config/settings.json`（用户）合并 `settings.example.json`（模板默认）。打包后写 `%APPDATA%/LLMPet`。

### Phase 3 — 吃文件 + 好感度 + 饥饿值（本次完成）
见下方"Phase 3 详情"。

## Phase 3 详情

**数值系统** `src/systems/stats.py` `PetStats`
- 好感度 affection：初始 0，范围 [-100, 100]。
- 饥饿值 hunger：初始 100（100=饱，0=饿），范围 [0, 100]。
- 持久化到 `data/stats.json`，每次变化自动钳制 + 存盘 + 发 `changed` 信号。

**数值面板** `src/ui/stats_panel.py` `StatsPanel`
- 显示精确数值，锚定在角色右上角、随角色移动，面板本身也能拖动调整偏移。

**可吃文件判定** `src/systems/file_eater.py`
- 规则：`.txt` + 文件名含「食物」+ 小于 2KB。`scan_paths` 留空默认扫桌面（含 OneDrive 重定向）。
- `consume()` 走**系统回收站**（send2trash，可恢复）；没装 send2trash 时拒绝删除而非硬删。

**LLM 品尝判定** `src/systems/food_judge.py` `FoodJudgeWorker`（后台 QThread）
- 空文件：直接 +10 饥饿，不调 LLM。
- 有内容：LLM 返回 JSON `{hunger, affection, comment}`。积极(夸奖) +20~40 饥饿/+1~3 好感；平淡中间；消极 低值甚至扣好感。同时回一句点评（"好好吃！"），显示在头顶气泡。

**行为大脑** `src/behavior/feeding.py` `FeedingController`
- 饥饿衰减：每秒 -1（测试值，配置 `decay_interval_ms`/`decay_amount` 可调）。
- 觅食：hunger < 60(`forage_threshold`) 触发扫描；没找到每 30s 再扫；找到就一路吃到吃完或吃饱。
- 饥饿惩罚：hunger=0 且无文件可吃 → 每 30s 掉 5 好感。
- **吃文件期间暂停饥饿衰减**（否则吃到 100 掉到 99 会反复触发，且 LLM 判定耗时期间会一直掉）。

**走到文件位置吃** `src/systems/desktop_icons.py` + `pet_window.walk_to()`
- 纯 ctypes 跨进程读 Explorer 桌面 ListView，拿到图标真实屏幕坐标。`locate(文件名)` 返回坐标。
- 流程：觅食记下"家"位置 → 逐个文件 `locate` → `walk_to` 走过去 → 原地播 eat 动画 + 判定 + 点评 + 移回收站 → 下一个同样走过去 → 全部吃完/吃饱走回"家" → 恢复待机。
- 退化：图标找不到（如刚建文件桌面没刷新出来）时原地吃，不影响功能。

## 配置项（config/settings.json）
```
pet.wander                    随机走动开关，默认 true（当前用户配置设为 false）
file_eater.enabled            Phase 3 总开关，默认 true（同时管饥饿衰减+觅食）
file_eater.forage_threshold   觅食触发阈值，默认 60
file_eater.decay_amount       每次衰减量，默认 1
file_eater.decay_interval_ms  衰减间隔，默认 1000（测试期 1 秒 1 格）
file_eater.forage_interval_ms 觅食重试间隔，默认 30000
file_eater.starve_interval_ms 饥饿惩罚间隔，默认 30000
file_eater.starve_penalty     每次惩罚好感，默认 5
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
- 真机视觉验证"走过去吃"的走路手感（建个 <2KB 的 `xxx食物.txt`，等饥饿掉到 60 以下看效果）。
- 可选：`eat_until` 配置项（吃到某值就停，留余量别每次吃到撑）。
- 可选：把"饥饿衰减"和"吃文件"拆成两个独立开关（现在都由 `file_eater.enabled` 控制）。
- 待生成 sprite：wave / jump（response_parser 已支持解析，但没对应动画，暂回退 idle）。
- Phase 1 漏的系统托盘图标。

## 已知局限
- 走到文件位置依赖桌面图标坐标：新建文件后桌面要 1~2 秒刷新出图标才找得到；受"自动排列/对齐网格"、多显示器、OneDrive 重定向影响。找不到时退化为原地吃。


