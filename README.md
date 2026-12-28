# 扣点研习室 · Koudian Dojo

## [⬇ 直接下载 Windows x64 版 EXE（38.5 MB）](https://github.com/Flamek1dnzZ/koudian-dojo/releases/download/v0.2.0-alpha.1/KoudianDojo-v0.2.0-alpha.1-windows-x64.exe)

**双击运行，免装 Python，支持离线练习。** 测试版尚未签名。 [v0.2.0-alpha.1 版本说明与 SHA-256](https://github.com/Flamek1dnzZ/koudian-dojo/releases/tag/v0.2.0-alpha.1)

扣点研习室是一款山西扣点麻将练习与复盘工具。你可以从 16,758 道题中挑选局面，也可以手动录入自己打过的一手牌。

打四筒能进 32 张，打六万能进 38 张。上家刚报听，你愿意用这 6 张进张换一次更稳的出牌吗？

在扣点研习室，你先自己选牌，再看两种打法各自能摸什么、摸到后怎么打、最后能听什么。把同一手牌里的上家改成未听，再算一次，就能看出防守对选择有多大影响。

![新版完整牌桌，查看三家牌河和听牌状态，点击手牌作答](docs/studio-table.png)

## 三分钟试一题

1. 进入「攻防取舍」，打开第一道引导题，试着打四筒。
2. 答完点「进张与风险详解」，在「综合次选」与「纯进攻」之间切换，查看共同进张和各自独有的牌。
3. 进入下一题。手牌和牌河保持不变，三家都未听。看看你的选择有没有变化。

<details>
<summary>展开看第一题的参考分析</summary>

| 打法 | 向听 | 未见进张上限 | 取舍 |
| --- | ---: | ---: | --- |
| 四筒 | 1 | 32 张 | 综合首选。四筒低于接炮门槛，进张后的听口也较好 |
| 五条 | 1 | 37 张 | 综合次选。多 5 张进张，但后续有效听口平均较少 |
| 六万 | 1 | 38 张 | 单看进攻领先，上家报听后有点炮风险 |

四筒与六万两条路线各有 17 张共同进张，另外分别有 15 张和 21 张独有进张。每种牌从 4 张开始，扣掉手牌、牌河和已知碰杠。未见牌也可能在对手手中。

上家打过九万，仍可能从七八九万中拆出九万，留下七八万听六九万。推演命中次数用来比较风险，不能直接换算成实战点炮率。

![进张与风险详解，比较四筒与六万的进张来源和点炮风险](docs/studio-analysis.png)

</details>

## 同一手牌，沿两条路线试打

答题后点「同牌序推演」，选一张牌让两条路线同时摸到。试着摸三筒，看哪条路线能先听牌。你可以撤回这次摸牌，换一张再试。

![同牌序推演，两条路线和每种牌的未见张数](docs/studio-draws.png)

## 按自己的薄弱项练习

在「分级题库」里选择难度、知识点和范围，每组最多 10 题。完成后可以到「错题重练」再做一次，或从「复盘记录」回看当时的选择。

![分级题库，按难度、知识点和做题记录筛选](docs/studio-bank.png)

## 从源码运行

如需从源码运行，建议安装 64 位 Python 3.11 或 3.12，保留安装器中的 Tcl/Tk 和 Python Launcher。下载并解压源码，或用 Git 克隆项目。进入项目目录，在 PowerShell 运行以下命令。

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe studio_qt.py
```

依赖安装完成后，双击下列文件即可再次启动。日常练习无需账号、API Key、在线服务或预先训练模型。

| 入口 | 适合的场景 |
| --- | --- |
| **启动练习.cmd** | 完整版，支持记录成绩、导入牌局、对练和错题复习 |
| **启动界面预览.cmd** | 只读预览，适合试题、查规则和对比打法，不写入个人成绩 |
| **自检.cmd** | 运行自动测试、完整版和预览界面检查 |

使用现有虚拟环境时，也可以直接运行 `python studio_qt.py` 或 `python mac_preview.py`。旧版 Tk 界面保留在 dojo_ui.py。当前界面针对 Windows 字体和缩放设计，其他系统尚未验证。

## 可以怎么练

- **新手规则**　从面子、将牌到扣点报听、碰杠、攻防与特殊牌型。每章都有小测和对应练习。
- **分级题库**　16,758 道去重题，含 14,912 道起手题与 1,846 道中盘题。可按难度、知识点和作答记录筛选。
- **专项训练**　通过 22 个引导局面学习牌效、扣点听口、攻防取舍、保留暗刻和特殊牌型，再进入同类题库。
- **打法对照**　列出首选、次选和自己的选择。完整版可指定相同摸牌，比较两条路线接下来最多三摸的变化。
- **一局对练**　与三家模拟玩家练习弃牌，结束后按回合复盘，选出想重做的那一手。

### 录入一手自己的牌

在完整版打开「导入牌局 → 手动录题」。用 `m` 表示万，`p` 表示筒，`s` 表示条，`1z` 到 `7z` 依次表示东、南、西、北、中、发、白。

| 输入项 | 示例 |
| --- | --- |
| 手牌，含刚摸到的牌 | `4566m4567p567899s` |
| 其他明牌 | `2z7m3p1z` |
| 上家弃牌，勾选已听 | `3s7p4z9m` |
| 对家弃牌 | `2p1s6z1m` |
| 下家弃牌 | `8p5m3z9s` |
| 剩余牌数 | 67 |

自己的碰杠另填全组。已被碰杠的牌和正在判断的来牌只计一次。手动录题时，对手碰杠可放进其他明牌扣减余量，推演暂按对手没有副露估算暗手长度。

## 参考答案如何产生

- **规则与牌效**　当前规则采用三点起自摸、六点起接炮，字牌十点。结构听牌还要检查是否留有可接炮的未见牌。一向听时继续搜索下一摸与再舍牌，二向听及以上只展开一层。
- **防守**　按三家听牌状态，用同一套未见牌最多抽样 96 组假设手牌。对手模型只覆盖部分牌形，尚未用大量真实对局校准。
- **训练与判题**　起手题由本地自我对弈的 144,600 个训练编号重建和筛选。中盘题来自核验过的复演区间。固定策略负责判题，同分也通过。实验性强化学习策略仅作对照，题目难度由程序估计。
- **适用范围**　不同房间的规则和结算可能有差异。碰杠练习主要比较补牌前牌效，模拟局尚未覆盖全部杠分、抢杠与赔付情形。综合评分用于解释排序，无法保证实际收益。

## 隐私与本地数据

公开版支持手动录题，保留了少量仅含牌面和局面状态的教学样例。项目不采集屏幕，不连接游戏客户端。原始对局图片、识别模板、私人进度、训练检查点和开发日志均不随源码分发。

EXE 沿用上一版的 %LOCALAPPDATA%\KoudianDojo\dojo.sqlite3。源码版在项目目录的 `dojo.sqlite3` 中保存答题与对练记录。可在关闭程序后备份此文件。请勿将数据库、真实对局截图、账号信息或本机路径附在公开 Issue 中。

## 开发与验证

| 模块 | 作用 |
| --- | --- |
| [studio_qt.py](studio_qt.py) · [mac_preview.py](mac_preview.py) | 完整版入口、Qt 牌桌、规则和解析界面 |
| [core.py](core.py) · [koudian.py](koudian.py) | 牌型、扣点规则与出牌排序 |
| [efficiency.py](efficiency.py) · [strategy.py](strategy.py) | 二步牌效与对手听牌抽样 |
| [dojo.py](dojo.py) · [route_review.py](route_review.py) | 判题、复盘与对照解析 |
| [curriculum.py](curriculum.py) · [courses.py](courses.py) | 题库分级、选题与课程 |
| [training.py](training.py) · [evaluate_policy.py](evaluate_policy.py) | 本地自我对弈与策略评估 |

在已安装依赖的环境中运行以下命令。自检和题库审核不会开始持续训练。

```powershell
python -m unittest
python studio_qt.py --self-test
python mac_preview.py --check --no-snapshots
python audit_bank.py
```

训练是可选实验。运行 `python training.py --games 8` 会在本地创建或更新 `policy.json`。如需持续训练和暂停，可使用对应的两个命令脚本。重新建库会改写随附题库，建议在独立副本中进行。

## 反馈与许可

欢迎提交可复现的争议牌例。请附上版本、牌码、三家听牌状态、你会打的牌和理由。特别希望了解哪些房规或攻防判断与你平常的打法不同。

原创代码采用 [MIT 许可](LICENSE)。第三方成果保留原有声明。

- [EndlessCheng/mahjong-helper](https://github.com/EndlessCheng/mahjong-helper) 的牌效搜索与速度评分已适配扣点规则，见 [MIT 声明](third_party/mahjong-helper/LICENSE)。
- 练习流程参考 [iqichen/konten-dojo](https://github.com/iqichen/konten-dojo)，见 [MIT 声明](third_party/konten-dojo/LICENSE)。
- 牌面源自 [FluffyStuff/riichi-mahjong-tiles](https://github.com/FluffyStuff/riichi-mahjong-tiles)，见 [CC0 声明与修改说明](third_party/riichi-mahjong-tiles/README.md)。
- Windows 包使用 [Qt 6.10.3](https://download.qt.io/archive/qt/6.10/6.10.3/submodules/) 与 [PySide6、Shiboken 6.10.3](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=v6.10.3) 的动态库，适用 [LGPLv3](https://www.gnu.org/licenses/lgpl-3.0.html)。可从本版本源码使用自行构建的兼容库运行。相关许可文本随 EXE 一起打包。旧版 Tk 界面另用 Pillow。
