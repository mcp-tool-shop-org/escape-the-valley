<p align="center">
  <a href="README.ja.md">日本語</a> | <a href="README.md">English</a> | <a href="README.es.md">Español</a> | <a href="README.fr.md">Français</a> | <a href="README.hi.md">हिन्दी</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt-BR.md">Português (BR)</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/mcp-tool-shop-org/brand/main/logos/escape-the-valley/readme.png" width="400" alt="Ledger Trail: Escape the Valley">
</p>

<p align="center">
  <a href="https://github.com/mcp-tool-shop-org/escape-the-valley/actions"><img src="https://github.com/mcp-tool-shop-org/escape-the-valley/workflows/CI/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/escape-the-valley/"><img src="https://img.shields.io/pypi/v/escape-the-valley" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT License">
  <a href="https://mcp-tool-shop-org.github.io/escape-the-valley/"><img src="https://img.shields.io/badge/Landing_Page-live-blue" alt="Landing Page"></a>
</p>

<p align="center">
  <em>A survival game where the trail is the teacher and the ledger keeps you honest.</em>
</p>

---

## 这是什么？

Escape the Valley 是一款《俄勒冈小径》风格的生存游戏，可在您的终端中运行。带领一群定居者穿越程序生成的荒野。在应对事件、危险和艰难选择时，管理食物、水、篷车状况和士气。

一个可选的 AI 游戏主持人（由 Ollama 提供支持）以三种不同的叙事风格讲述您的旅程。一个可选的 XRPL Testnet 账本背包会跟踪您的物资变化，作为链上收据——证明您幸存下来，或者证明您尝试过。

## 最新内容

**1.3.5** — 现在，在trail事件或中断的XRPL背包设置过程中进行保存，程序将从上次中断的位置继续，操作更加流畅。全屏 TUI 修复了叠加渲染、窄终端焦点边框、路线分支图以及底部栏布局的问题，同时`trail status`改进了窄宽度文本的换行和浅色终端的可读性。手册页面现在共享统一的浅色和深色主题，并且`npx @mcptoolshop/escape-the-valley`启动了v1.3.5二进制文件。

**1.3.4** — XRPL Testnet 清除不再会将一个诚实的旧存档变成 `FAIL`：`trail ledger proof` 报告 `INCONCLUSIVE` 并命名缺失的帐户（当 Testnet 已重置时），而存档的数学或备忘录不一致时，仍会报告 `FAIL`，并且 `trail ledger reconcile` / `trail ledger wallet` 会解释重置，而不是盲目地重试。经典的 CLI 营地提示现在可以接受操作名称和明确的前缀，以及数字（#22），`trail status` 显示扩展的装备（#23、#106），导入 `escape_the_valley.cli` 不再在导入时重新配置 `stdio`（#27、#105），并且 Linux 发布二进制文件在 `ubuntu:22.04` 中构建，具有经过验证的 `GLIBC <= 2.35` 下限。

**1.3.3** — 在分支处重新加载存档现在会将您带回营地，从您离开的地方开始，因此重新加载的流程与您从未关闭的流程相同（#41）。现在，每次死亡都会报告其原因，包括在休息、狩猎、修理、严格配给或因事件受伤时死亡；这些信息会传递到 Trail Ledger、统计数据和游戏主持人的记忆中（#42）。

**1.3.2** — 每个 `event_id` 的冷却时间（`N=4`）可防止相同的事件骨架在连续或接近连续的回合中重复出现（#21；1.3.1 → 1.3.2 将事件抽签移动到重复发生之后，因此在 1.3.1 中保存的流程在升级到 1.3.2 后会以不同的方式继续，因为事件抽签会移动。在同一版本中，相同的种子和相同的选择会产生相同的流程）。关闭 GM 的 CLI 结果面板会一次性呈现回退摘要（#20），选择提示会删除尾部的双重标点符号，并且 `1 mile remaining.` 使用单数语法。损坏的 `.trail/secrets.json` 文件会在重写之前被隔离（#31.7）。`THIRD_PARTY_NOTICES*.txt` 和 `trail licenses` 的输出在所有平台上都标准化为 LF，并且 CI 会验证提供的许可证的完整性，与下载的 python-build-standalone 存档进行比较（#31.1、#31.2、#31.3、#31.5）。

**1.3.1** — CLI 流程（`trail new` / `trail continue`）现在会发出记忆卡和规范的死亡原因，就像 TUI 一样（`trail stats`、Trail Ledger 死亡天数和 GM 记忆摘要在两种模式下都有效）。TUI 放弃货物会报告实际丢弃的货物。分支路线提示不再消耗一回合的篷车维护或泄压阀冷却时间。在相同的种子上重新运行会获得不同的 `run_id`，用于 XRPL 备忘录。GitHub 发布 / `npx` 二进制文件现在捆绑了 `xrpl-py`。Windows 管道输出（`cp1252`）不再因 Rich 框绘制字符而崩溃（#19）。

**1.3.0** — 四个您可以实际达成的结局，包括“饱经风霜”。篷车是一种威胁，而不是整个游戏。早期冬季会减缓标记年份的速度。沙漠中的浅滩会避开沙地。狩猎会说明谁受伤了。`npx @mcptoolshop/escape-the-valley` 启动 v1.3.0 二进制文件（它一直停留在已死的 v1.1.1 GitHub 构件上）。

**1.2.1** — PyPI 轮子实际上会上传（Metadata-Version 2.3）。与 1.2.0 相同的产品。

**1.2.0** — GitHub 发布二进制文件启动（事件库 + 样式表捆绑；烟雾断言 `--help` 和 ≥200 个事件）。`trail ledger proof` 审核加载的存档。TUI 显示种子/教义/转折/士气；`c` 循环速度；账本菜单 `R` 证明此存档。HUD 在 80×24 和 120×30 时可读。

**1.1.1** — `pip install "escape-the-valley[voice]"` 实际上会安装（额外的内容已固定到一个未发布的包）。PyInstaller 二进制文件不再引入语音额外内容。

**1.1.0** — 流式叙述、分级结局、可能导致受伤的事件、链上对账证明、运行构件。

附加到 v1.1.0 和 v1.1.1 GitHub 发布中的二进制文件无法启动（冻结的入口点中的相对导入）。使用 `pip install escape-the-valley` 或 v1.2.0+ GitHub 二进制文件 / `npx` 启动器。

## 快速入门

```bash
pip install escape-the-valley

# Zero-prerequisite npm launcher (GitHub v1.3.5 binary; v1.1.0 and v1.1.1
# artifacts do not start):
#   npx @mcptoolshop/escape-the-valley tui --seed 42

# Launch the full-screen TUI (recommended)
trail tui --seed 42

# Resume a saved game
trail tui --continue

# Spoken voice (opt-in; needs pip install "escape-the-valley[voice]").
# AI narration is already on by default when Ollama is running;
# pass --gm-off to disable the GM. --voice does not turn the GM on.
trail tui --seed 42 --voice

# With voice pacing control
trail tui --seed 42 --voice --voice-pace slow

# Without AI narration (deterministic mode; same seed and choices give the same run in this version)
trail tui --seed 42 --gm-off

# Use a specific Ollama model
trail tui --seed 42 --model mistral
```

## 如何玩

每个回合，您都会从营地中选择一个操作：

| 操作 | 它会做什么 |
|--------|-------------|
| **Travel** | 向山谷出口移动。消耗食物和水。有发生故障和事件的风险。 |
| **Rest** | 治疗队伍，恢复士气。消耗物资，但没有进展。 |
| **Hunt** | 消耗弹药以增加获得食物的机会。在森林和草原中效果更好。 |
| **Repair** | 消耗一个备用零件来修理篷车。对于生存至关重要。 |

**事件**会中断旅程，并提供选择（A/B/C）。谨慎的选择更安全，但会消耗时间。大胆的选择更快，但风险更大。没有总是正确的答案。

**篷车至关重要。**如果它在没有零件的情况下发生故障，游戏就结束了。使其保持在半个以上状态，并进行维护（休息然后修理），以获得临时的故障抵抗力。

**速度**控制速度与安全。稳定是默认设置。快速速度可以覆盖更多的地面，但会消耗更多的物资并更快地损坏篷车。

**泄压阀**（严格配给、绝望的修理、放弃货物）用于紧急情况。它们有副作用和冷却时间——是最后的手段，而不是策略。

有关更深入的提示，请参阅[生存指南](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/survival-guide/)。

## GM 配置文件

AI 叙述者决定了语气，而不是机制。所有三个配置文件都玩相同的游戏。

- **Chronicler**——朴实、务实、简洁。极少民间传说。记录了发生的事情。
- **Fireside**——严肃的篝火故事讲述者。微妙的怪异时刻。默认设置。
- **Lantern-Bearer**——怪异且介于两者之间，但仍然以后果为基础。最特别的一个。

设置为 `--gm-profile`：`trail tui --gm-profile lantern`

## 补给

游戏追踪两种类别中的 12 种资源类型：

**消耗品：**食物、水、柴火、药品、盐、弹药、油灯油、布

**装备：**零件、绳索、工具、靴子

5 种核心补给品（食物、水、药品、弹药、零件）是最重要的。扩展补给品，如柴火、盐、油灯油和布，增加了游戏的深度：柴火为夜间营地提供燃料，盐可防止食物腐烂，油灯油可确保夜间旅行更加安全，布可修补装备和马车罩。

## Ledger Backpack（可选）

Ledger Backpack 追踪您的 5 种核心补给品（食物、水、药品、弹药、零件），并将它们作为 XRPL Testnet 上的令牌。每个城镇检查点都会在链上记录一个结算收据。在您的游戏结束时，您的 trail 账本将包含交易 ID，任何人都可以查看 Testnet，直到下次清除：Testnet 会不时重置，这将删除其中的所有帐户。重置后，旧存档中的 `trail ledger proof` 会报告 INCONCLUSIVE 并命名缺失的帐户；单独的重置操作不会导致它报告 FAIL（[手册](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/xrpl-ledger/#when-the-testnet-is-reset)）。

完全可选。即使禁用它，游戏玩法也完全相同（默认设置）。从 TUI 中的 L 菜单或通过 CLI 启用它：

```bash
trail ledger enable
trail ledger status
trail ledger reconcile  # retry failed settlements
trail ledger proof      # PASS / FAIL / INCONCLUSIVE on this save
```

在 TUI 中，**L** 打开账本菜单；背包开启时，**R** 验证此存档（结果相同）。它不会休息。

捆绑在 `npx` / GitHub 发布二进制文件中；对于 `pip` 安装，运行 `pip install "escape-the-valley[xrpl]"`（或 `pip install -e ".[xrpl]"`）以获取 `xrpl-py` 依赖项。

## 命令

| 命令 | 描述 |
|---------|-------------|
| `trail tui` | 启动全屏 Textual UI |
| `trail new` | 开始新的游戏（经典 CLI 模式） |
| `trail play` | 继续已保存的游戏（经典 CLI 模式） |
| `trail status` | 显示队伍、马车和补给 |
| `trail journal` | 显示最近的日志条目 |
| `trail self-check` | 检查游戏环境的健康状况 |
| `trail version` | 显示版本 |
| `trail licenses` | 显示许可协议和第三方通知（或 `trail --licenses`） |
| `trail ledger status` | 显示背包状态 |
| `trail ledger enable` | 启用 XRPL 背包 |
| `trail ledger disable` | 禁用 XRPL 背包 |
| `trail ledger settle` | 手动结算检查点 |
| `trail ledger reconcile` | 重试失败的结算 |
| `trail ledger proof` | 验证加载的存档（PASS/FAIL/INCONCLUSIVE） |
| `trail ledger wallet` | 显示钱包详细信息 |
| `trail stats` | 显示游戏统计信息和记忆卡（支持 `--json`、`--gm`） |
| `trail postcard` | 打印游戏结束时的明信片（支持 `--save`） |
| `trail parcel send <addr> <supply> <amount>` | 向其他旅行者发送补给 |
| `trail parcel list` | 列出收到的包裹 |
| `trail parcel accept <id>` | 接受待处理的包裹 |
| `trail parcel sent` | 列出您已发送的包裹 |
| `trail wallet share` | 打印您的钱包地址以进行交易 |

## 警告提示

默认情况下，游戏会显示详细的警告，以帮助新玩家尽早发现危险。经验丰富的玩家可以切换到最小模式，该模式仅显示临界警告（最后一刻、关键威胁）：

```bash
trail tui --callouts minimal
trail new --callouts minimal
```

## 故障排除

**如果出现任何问题，请首先运行 `trail self-check`。** 它会报告 Ollama 是否可访问、您的存档是否加载以及安装了哪个模型。常见问题以及如何解决：

| 症状 | 原因 | 解决方法 |
|---------|-------|-----|
| **Generic / no narration** | Ollama 未运行（GM 是可选的，并且会回退，不会导致游戏无法运行） | 启动 Ollama（`ollama serve`），或以确定性方式使用 `--gm-off`。运行 `trail self-check` 进行确认。 |
| **账本待处理/结算失败** | XRPL Testnet 是一个公共测试网络，有时不稳定 | `trail ledger reconcile` 会重试失败的结算；当网络恢复时，再次运行它。无论如何，本地的补给都是正确的。 |
| **“不在 XRPL Testnet 上”** | Testnet 已重置，这将删除其中的所有帐户 | 您的存档没有问题，并且本地的补给是正确的。验证会读取 INCONCLUSIVE，并且无法在旧帐户上进行结算。 |
| **Save won't resume** | 从不同的工作目录启动，或者 `.trail/run.json` 在写入过程中被截断 | 确认您位于开始游戏的位置（存档位于 `.trail/run.json` 中）。如果损坏，引擎会在拒绝之前将 `.trail/run.json.corrupt-<timestamp>` 隔离；从备份中恢复或从种子开始新的游戏。 |

第一个叙述回合会加载模型，可能需要 10-30 秒——这是正常的，不是卡顿。完整详细信息：[故障排除手册](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/troubleshooting/)。

## 要求

- **PyPI（`pip install escape-the-valley`）：** Python 3.11+（以及可选的 `[xrpl]` 或 `[voice]` 附加组件）
- **独立/npm 启动器（`npx @mcptoolshop/escape-the-valley`）：** Node.js 18+（下载预构建的 GitHub 发布二进制文件，其中包含 `xrpl-py`；不需要 Python 安装，而 `--voice` 需要 `pip` 安装）
- **Ollama**（可选，本地 AI 叙述）

## 安全性

没有遥测。没有帐户。默认情况下，GM 叙述是开启的（HTTP 连接到本地 Ollama）；传递 `--gm-off` 以禁用。直到 `trail ledger enable`（仅限 Testnet），XRPL 才会关闭。语音是可选的（`--voice`）。有关完整的威胁模型，请参阅 [SECURITY.md](SECURITY.md)。

## 许可

MIT——运行 `trail licenses`（或 `trail --licenses`）以查看游戏的许可协议和第三方依赖项通知（也附加到每个 GitHub 发布中，每个平台一个文件：`THIRD_PARTY_NOTICES-<os>-<arch>.txt`）。

由 <a href="https://mcp-tool-shop.github.io/">MCP Tool Shop</a> 构建
