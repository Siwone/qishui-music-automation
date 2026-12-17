# 汽水音乐自动化 v1.5.4：从原版 v1.4.3 到双模式无损音质挂机

> **原文地址**：[guyue1337/qishui-music-automation](https://github.com/guyue1337/qishui-music-automation)  
> **本文基于原作者开源项目改造，感谢作者贡献**  
> **本地版本**：v1.5.4 | **基线版本**：v1.4.3 (commit `8473b2c`)

---

## 前言

[汽水音乐自动化](https://github.com/guyue1337/qishui-music-automation) 是一个通过 ADB + OCR 实现 UI 级自动化的开源项目，能在不修改 App 的前提下自动完成汽水音乐（抖音系音乐 App）的广告观看、奖励领取等流程。

我在原版 v1.4.3 的基础上做了一些局部改造，主要解决了几个原版存在的缺陷，并新增了"免费听 / 无损音质"双模式统计。整理出来供原作者参考，也方便其他使用者了解改动细节。

---

## 一、修复的原版缺陷

以下问题在原版 v1.4.3 上可复现，建议优先采纳：

### 1. `.bat` 文件为纯 LF 换行，双击后窗口一闪而过

**现象**：双击 `一键启动.bat` 或 `环境自检.bat`，黑窗口出现后立即消失，没有任何输出。

**原因**：打包脚本 `_build_package.py` 的 `write_text()` 以 `\n` 写入，未转换为 CRLF。Windows cmd 解析纯 LF 换行的批处理时行为异常，整个文件被当作单条命令执行后立即结束。

**验证**：
```
一键启动.bat    CRLF=0   裸LF=13
环境自检.bat    CRLF=0   裸LF=13
```

**建议**：`write_text()` 增加 `newline="\r\n"`，或在打包收尾统一执行一次 CRLF 转换。仓库 `.gitattributes` 已配置 `*.bat text eol=crlf`，但该配置只作用于 git checkout，不影响脚本运行时生成的文件。

---

### 2. 启动脚本中的中文 `echo` 在 `chcp 65001` 下解析错位

**现象**：`启动.bat` 输出到某一行后报
```
'启动.bat'，或先建立」 is not recognized as an internal or external command
```

**原因**：`chcp 65001` 下 cmd 解析 UTF-8 批处理中的多字节字符时存在行内偏移问题，含全角引号 `「」` 的 `echo` 行会把后半段文字当成命令执行。

**建议**：批处理内的提示文本统一使用 ASCII，或整体改为 GBK 编码并去掉 `chcp 65001`。项目内已有此惯例（`一键启动.bat` 全部使用英文提示），但 `启动.bat` 未遵循。

---

### 3. `REWARD` ROI 下边界 0.66 偏窄，领奖按钮可能被裁掉

**现象**：广告结束后的「领取奖励」弹窗，在部分机型上按钮位置偏低（实测约 0.65～0.70），超出 `FAST_REWARD_ROI` 的下边界，OCR 裁剪时被切掉，导致该轮识别不到领奖按钮。

**影响**：`cap_stop_or_claim()` 因此判定「没有待领奖励」，在上限边界处直接停机，丢掉最后一条。

**改动**：
```python
# screen_adapt.py & qishui_auto.py
- REWARD = (0.10, 0.38, 0.90, 0.66)
+ REWARD = (0.08, 0.30, 0.92, 0.80)
```

两处需保持相等，否则 `screen_adapt.adapt_roi()` 的 `_same()` 判断失效，屏幕形态自适应不会生效。

---

### 4. 未识别「恭喜获得 …」确认弹窗的「开心收下」按钮

**现象**：领奖成功后弹出
```
恭喜获得
第30日无损音质
权益截止 2027年1月2日24:00
[ 开心收下 ]
```

脚本不认识这个按钮，弹窗关不掉，流程卡住；到上限时 `cap_stop_or_claim()` 也认为流程已结束，直接停机。

**原因**：`REWARD_TARGETS` 仅包含 `继续互动 / 领取奖励 / 继续观看`，`CLOSE_TARGETS` 与 `OVERLAY_CLOSE_LABELS` 均无「开心收下」。

**改动**：
```python
CONFIRM_TARGETS = ["开心收下", "开心领取", "收下"]
REWARD_TARGETS = ["继续互动", "领取奖励", "继续观看"] + CONFIRM_TARGETS

TARGET_ROI["开心收下"] = {"x": (0.10, 0.90), "y": (0.42, 0.92)}
CENTER_TARGETS |= set(CONFIRM_TARGETS)
```

**注意**：该按钮只负责关闭弹窗，**不能计入"看完一条"**，否则一次领取会被统计成两条。GUI 侧需在计数前排除 `CONFIRM_TARGETS`。

---

### 5. 设备在程序启动后才连接时，免费听天数不会自动读取

**现象**：程序启动时未连手机，之后插上 USB 并识别成功，界面天数一直显示 `--`。

**原因**：`days_bootstrap_worker()` 只在启动后的 4/8/15/25/40 秒各尝试一次，之后不再重试；`apply_device_info()` 检测到设备上线时也没有触发补读。

**建议**：在 `apply_device_info()` 中监听「未连接 → 已连接」的状态跃迁，触发一次 `_reload_days_async()`，并加 60 秒节流避免轮询抖动时反复触发。

---

## 二、功能扩展：双模式无损音质挂机

原版只有「免费听」一套统计。本地在「天数」卡片上增加了模式切换，两种模式各存一套天数、累计条数、起始值与上限，互不覆盖。

### 1. 双运行模式：① 免费听 / ② 无损音质

```python
# qishui_gui.py
S.mode = "free"                      # 或 "lossless"
S.vip  = _new_vip_slot(per=3, cap=30)
S.lossless = _new_vip_slot(per=1, cap=7)

def slot_for(mode): ...
def cur_vip(): ...
```

持久化格式相应调整（`load_vip()` 保留了旧单套格式的兼容分支）：
```json
{ "mode": "free", "free": {...}, "lossless": {...} }
```

**关键设计**：两种模式共用同一个「领取奖励」按钮，**模式只决定统计归属，不改变识别词**。早期版本曾按模式切换 `REWARD_TARGETS`，结果无损模式下匹配不到按钮，落到了 `CLOSE_TARGETS` 兜底，反复点击右上角「领取成功」胶囊（坐标 945,148），一条都领不到。

### 2. 无损天数识别

无损权益的进度文案为「第N日无损音质+360音效」，其中的日数即累计天数。新增三级正则，按优先级取：

```python
LOSSLESS_DAY_STRICT_RE = r"第\s*(\d{1,3})\s*[日天][^\d\n]{0,10}无损"
LOSSLESS_DAY_LOOSE_RE  = r"第\s*(\d{1,3})\s*[日天][^\d\n]{0,10}(?:360|音效)"
LOSSLESS_DAYS_RE       = r"无损(?:音质|畅听|音乐|sq)?\s*(\d{1,3})\s*[天日]"
```

优先取带「无损」的首页解锁卡片（准确），广告弹窗的「第N日360音效」作为兜底（该处显示的是领完之后的天数，通常比当前值多 1）。

扫描区域用新的 `LOSSLESS_DAYS_ROI = (0.04, 0.06, 0.96, 0.76)`，因为该文案出现在屏幕中央的弹窗上，而非右下角。

### 3. 换手机自动清零

按「序列号 + 型号 + 分辨率」生成设备指纹，指纹变化时清空 clicks / rounds / 两套天数，并后台重读。同一台设备重复轮询不会误清。

### 4. 广告间隙校准天数

原版只在「停在首页」且「天数为负或接近上限」时才读。本地改为：
- 每次点击成功后的间隙读一次（节流 8 秒，`REAL_DAYS_MIN_GAP`）
- 停在首页时无条件读（内部节流）
- 停止后单独起线程补读一次

`read_free_days()` 读不到时返回 `None`，不会覆盖已有值，因此高频调用是安全的。

---

## 三、个人定制（仅本地，不建议合入）

这两项是因为我自用、不分发，请作者按自己的判断处理，不影响上游：

1. **移除「开始 / 停止 / 达到上限」三处自动弹出的支持作者弹窗**  
   保留卡片上的手动入口，仅去掉自动触发。

2. **「支持作者」卡片改为紧凑布局**  
   `.donate-card` 由 `flex:1 1 auto; min-height:132px` 改为 `flex:0 0 auto; min-height:0`，图标与字号相应下调。

---

## 四、改动文件清单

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

## 五、复现所需的最小信息

如需复现第 4 项（确认弹窗）：
1. 任意模式挂机直到领到一条奖励
2. 观察领奖后出现的「恭喜获得 / 开心收下」弹窗
3. 原版会停在该弹窗不动，直到 `OVERLAY_BACK_IDLE` 触发返回

如需复现第 3 项（ROI 裁切），建议在 20:9 以上比例的机型上测试，并在 `save_debug()` 输出的标注截图里检查「领取奖励」是否位于 `y ≈ 0.66` 附近。

---

## 结语

本次改造基于原作者 [guyue1337](https://github.com/guyue1337) 的开源项目 [qishui-music-automation](https://github.com/guyue1337/qishui-music-automation)，感谢作者的贡献。所有改动均已在本机测试通过，欢迎原作者评估是否合入主线。

**源码地址**：[我的 Fork 仓库](https://github.com/your-username/qishui-music-automation)（待更新）

*本文档由本地修改整理，代码以仓库实际内容为准；如有疑问欢迎指出。*
