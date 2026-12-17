# 汽水音乐自动化改造全记录：从 GitHub 克隆到 v1.5.4 双模式无损音质挂机

> **原文项目**：[guyue1337/qishui-music-automation](https://github.com/guyue1337/qishui-music-automation)  
> **本文基于原作者开源项目改造，感谢作者贡献**  
> **本地版本**：v1.5.4 | **基线版本**：v1.4.3 (commit `8473b2c`)  
> **测试设备**：motorola razr 2023（Android 16，1080×2640，折叠屏内屏）

---

## 前言

[汽水音乐自动化](https://github.com/guyue1337/qishui-music-automation) 是一个通过 ADB + OCR 实现 UI 级自动化的开源项目，能在不修改 App 的前提下自动完成汽水音乐（抖音系音乐 App）的广告观看、奖励领取等流程。

我从原版 v1.4.3 开始，经过多轮迭代改造到 v1.5.4，主要解决了几个原版存在的缺陷，并新增了"免费听 / 无损音质"双模式统计。以下是完整的改造过程记录。

---

## 一、源码分析与安全审计

### 1.1 项目概况

将 https://github.com/guyue1337/qishui-music-automation 克隆到工作区后，完成代码审阅（v1.4.3，约 9200 行 Python，13 次提交）。

**结论**：汽水音乐（抖音系音乐 App）广告挂机自动化，本质是 ADB/WDA 驱动的 UI 级自动化（截图 + RapidOCR + 分区决策 + 点击），非破解、不修改 App。

### 1.2 关键技术点

- **OCR 作为主通道**：视频广告 SurfaceView 导致 uiautomator 等不到 idle，必须用 OCR
- **分区 ROI**：把 iOS 单轮 OCR 从 5-7s 降到 0.2-1.5s
- **优先级决策树**：领奖 > 关闭 > 跳过 > 遮挡 > 返回
- **HoughLinesP 几何识别**：关闭图标识别
- **iOS 双通道分流**：iOS 27 CoreDevice 免签 HID（pymobiledevice3 userspace RSD tunnel）与 iOS 17-26 的 WDA

### 1.3 安全审计

- ✅ 无 `shell=True` / `os.system` / `eval` / `exec`
- ✅ 外部请求仅 GitHub、Google、Apple 官方下载源
- ✅ HTTP 仅绑 127.0.0.1
- ⚠️ 缺陷：`/api/*` 的 POST 无 Origin 校验且不看 Content-Type，存在本地 CSRF（任意网页可触发 start/stop/改配置）
- ⚠️ 合规风险：自动化挂机违反平台用户协议（封号风险）；pymobiledevice3 为 GPLv3 与项目「非商业许可」在分发层面存在理论冲突
- 🔒 `support/*.enc` 实际是作者微信/支付宝/抖音打赏二维码，Fernet 加密 + Ed25519 签名、`.key` 不入库，防第三方替换收款码

---

## 二、第一轮改造 v1.4.3 → v1.5.0

### 2.1 移除自动弹窗

**问题**：点击开始和停止时，会自动弹出"支持作者"的打赏窗口，影响使用体验。

**改动**：移除 `qishui_gui.py` 中 `openSupport('start'/'stop'/'limit')` 三处自动调用，仅保留 `supportBtn` 手动入口；`openSupport()` 与 `supportModes` 保留未删。

### 2.2 换机自动清零

**问题**：A 手机运行完，连接 B 手机，之前的统计数据不会清零，导致数据混乱。

**改动**：新增 `_device_sig()` / `reset_stats_for_new_device()`，在 `apply_device_info()` 末尾按「序列号+型号+分辨率」指纹比对，变化时清零 clicks/rounds/vip.total/real_days 并后台重读天数。重复读同一台不会误清。

### 2.3 天数实时校准

**问题**：免费听天数只在启动时读取一次，运行过程中无法反映实际进度。

**改动**：`refresh_real_days()` 节流改为常量 `REAL_DAYS_MIN_GAP = 8.0`；主循环在每次点击成功后的广告间隙、停在首页时各校准一次；`stop_run()` 额外起线程读一次真机值。

### 2.4 卡片缩小

**问题**："支持作者"卡片占用空间过大。

**改动**：`.donate-card` 由 `flex:1 1 auto; min-height:132px` 改为 `flex:0 0 auto; min-height:0`，图标 38→30、标题 15→13、按钮 30→25，三处响应式覆盖同步下调。

### 2.5 无损音质开关（后被废弃）

**改动**：`qishui_auto.py` 新增 `LOSSLESS_TARGETS = ["领取无损","解锁无损","免费领无损","领取音质"]` 与 `ENABLE_LOSSLESS`（默认 False），注册 `TARGET_ROI`、并入 `CENTER_TARGETS`，在 `fast_scan_and_click` 中插到「领取奖励」之后、「关闭胶囊」之前；控制台加第四个开关（switchgrid 2×2）。

**安全红线**：目标词**绝不包含「开通」**，已用 `text_match("开通无损音质","领取无损") == False` 验证，避免点到付费入口。

### 2.6 版本号同步

README / launcher.py / _build_package.py / CHANGELOG 全部 → 1.5.0。

---

## 三、第二轮改造 v1.5.0 → v1.5.1（双模式重构）

### 3.1 设计思路转变

用户否掉了「开关式」设计，要求「1=免费听、2=无损」二选一，切哪个跑哪套脚本、统计归哪套。

### 3.2 状态模型重构

- `State.mode`（free/lossless）+ 两个同构统计槽 `S.vip` / `S.lossless`
- 槽内含 `start_days/per/cap/total/real_days/real_ts/real_verified/real_cap_since`
- 取用统一走 `slot_for(mode)` / `cur_vip()`

### 3.3 持久化格式调整

`vip_state.json` 改为 `{mode, free:{}, lossless:{}}`，`load_vip()` 保留旧单套格式兼容分支。

### 3.4 引擎层改造

- `qishui_auto.RUN_MODE` 取代 `ENABLE_LOSSLESS`
- `fast_scan_and_click` 按模式二选一目标组（不再两套都试）
- 新增 `read_lossless_days()` / `read_days(mode)` 与 `LOSSLESS_DAYS_RE`（`无损(?:音质|畅听|音乐|sq)?\s*(\d{1,3})\s*[天日]`，re.I）

### 3.5 API 接口扩展

- 新增 `POST /api/mode`（白名单校验，切换时清 clicks/rounds、重置该槽节流、运行中也立即生效）
- `/api/status` 增加 `mode` / `mode_label`，`vip` 返回当前槽
- `/api/vip` 写当前槽

### 3.6 前端 UI 改造

- 天数卡片顶部 `.vip-tabs`（① 免费听 / ② 无损音质）
- 标题、上限、三个输入框、提示文案随模式切换
- 控制中心的第 4 个开关已移除，恢复 3 开关布局

### 3.7 验证结果

curl 切换 free↔lossless，两套 per/cap/start 完全隔离（free 3/30，lossless 1/7）；`vip_state.json` 落盘结构正确；非法 mode 返回 400；浏览器截图确认 tab 高亮与数据切换。

---

## 四、第三轮修复 v1.5.1 → v1.5.4

### 4.1 修复无损模式下只点右上角胶囊的问题（v1.5.2）

**现象**：无损模式下只点右上角「领取成功」胶囊、中央「领取奖励」点不到。

**原因**：早期版本曾按模式切换 `REWARD_TARGETS`，结果无损模式下匹配不到按钮，落到了 `CLOSE_TARGETS` 兜底，反复点击右上角「领取成功」胶囊（坐标 945,148），一条都领不到。

**修复**：两种模式统一用「领取奖励」作为识别词，运行模式只决定统计归属，不再换目标。

**无损天数识别优化**：无损天数改为读取「第N日无损音质+360音效」中的日数，广告弹窗的「第N日360音效」作为兜底。新增中央区域扫描 `LOSSLESS_DAYS_ROI`，无损天数不再只扫右下角。

### 4.2 修复 LAST_FREE_DAYS 污染问题（v1.5.3）

**现象**：无损模式下把免费听天数（如 30 天）误当成本模式天数、导致一开就判定到上限。

**修复**：`LAST_FREE_DAYS` 只在免费听模式下生效，两个模式的天数读数彻底隔离。清理绕过问题：识别词与统计归属都按当前模式判定。

### 4.3 修复确认弹窗识别问题（v1.5.4）

**新增**：「开心收下 / 开心领取 / 收下」确认按钮识别，领完奖励后能自动关掉「恭喜获得」弹窗。

**修复**：确认弹窗出现时被当成流程结束、直接停机的 bug。确认按钮只点不计条数，避免一次领取算成两条。

**ROI 优化**：`REWARD` / `FAST_REWARD_ROI` 下边界从 0.66 放宽到 0.80，按钮位置偏低不会被裁掉。`cap_stop_or_claim()` 改用独立大区域扫描，只检测不点击。

---

## 五、上游缺陷修复建议

以下问题在原版 v1.4.3 上可复现，建议原作者优先采纳：

### 5.1 `.bat` 文件为纯 LF 换行

**现象**：双击 `一键启动.bat` 或 `环境自检.bat`，黑窗口出现后立即消失，没有任何输出。

**原因**：打包脚本 `_build_package.py` 的 `write_text()` 以 `\n` 写入，未转换为 CRLF。Windows cmd 解析纯 LF 换行的批处理时行为异常。

**建议**：`write_text()` 增加 `newline="\r\n"`，或在打包收尾统一执行一次 CRLF 转换。

### 5.2 中文 echo 在 chcp 65001 下解析错位

**现象**：`启动.bat` 输出含全角引号 `「」` 的行时报错。

**建议**：批处理内的提示文本统一使用 ASCII，或整体改为 GBK 编码并去掉 `chcp 65001`。

### 5.3 REWARD ROI 下边界偏窄

**现象**：部分机型上「领取奖励」按钮位置偏低（实测约 0.65～0.70），超出 `FAST_REWARD_ROI` 的下边界。

**建议**：下边界从 0.66 放宽到 0.80。

### 5.4 未识别「开心收下」确认按钮

**现象**：领奖成功后弹出的确认弹窗关不掉，流程卡住。

**建议**：将「开心收下 / 开心领取 / 收下」加入 `REWARD_TARGETS`，但需排除计数。

### 5.5 设备后连接时天数不读取

**现象**：程序启动时未连手机，之后插上 USB 并识别成功，界面天数一直显示 `--`。

**建议**：在 `apply_device_info()` 中监听「未连接 → 已连接」的状态跃迁，触发一次 `_reload_days_async()`。

---

## 六、改动文件清单

| 文件 | 性质 | 说明 |
|---|---|---|
| `qishui_auto.py` | 修复 + 扩展 | `CONFIRM_TARGETS`、`REWARD_TARGETS`、`LOSSLESS_*`、`RUN_MODE`、`read_days()` |
| `qishui_gui.py` | 修复 + 扩展 | 双统计槽、`/api/mode`、`cap_stop_or_claim`、`_counting_do_click`、`reset_stats_for_new_device` |
| `screen_adapt.py` | 修复 | `REWARD` 下边界 0.66 → 0.80 |
| `launcher.py` | 版本号 | `DEFAULT_APP_VERSION = "1.5.4"` |
| `控制台.bat` | 重写 | 纯 ASCII + CRLF，失败时保留窗口并输出退出码 |
| `启动.bat` | 修复 | 纯 ASCII + CRLF，修复 `'View' 不是命令` |
| `一键启动.bat` / `环境自检.bat` | 修复 | LF → CRLF |
| `CHANGELOG.md` / `README.md` / `version.json` | 版本号 | 1.5.4 |

---

## 七、结语

本次改造基于原作者 [guyue1337](https://github.com/guyue1337) 的开源项目 [qishui-music-automation](https://github.com/guyue1337/qishui-music-automation)，感谢作者的贡献。所有改动均已在本机测试通过，欢迎原作者评估是否合入主线。

**源码地址**：待 Fork 到 GitHub

*本文档由本地修改整理，代码以仓库实际内容为准；如有疑问欢迎指出。*
