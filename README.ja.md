<p align="center">
  <a href="README.md">English</a> | <a href="README.zh.md">中文</a> | <a href="README.es.md">Español</a> | <a href="README.fr.md">Français</a> | <a href="README.hi.md">हिन्दी</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt-BR.md">Português (BR)</a>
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

## これは何ですか？

Escape the Valleyは、ターミナルで動作する、オレゴントレイル風のサバイバルゲームです。手続き的に生成された荒野を旅する開拓者のグループを率いましょう。イベント、危険、そして難しい選択を乗り越えながら、食料、水、馬車の状態、士気を管理します。

オプションのAIゲームマスター（Ollamaを搭載）が、3つの異なる語り口であなたの旅を語ります。オプションのXRPL Testnet台帳バックパックは、オンチェーンのレシートとして、あなたの物資の変化を追跡します。これは、あなたが生き残った、あるいは少なくとも試みたという証拠です。

## 新機能

**1.3.5** — trailイベントや中断されたXRPLバックパックの設定の途中で保存した場合、中断した場所からスムーズに再開できるようになりました。フルスクリーンTUIでは、オーバーレイの描画、狭いターミナルのフォーカス境界線、ルート分岐マップ、および下部のバーのレイアウトが修正され、`trail status`では、狭い幅での折り返しと明るいターミナルでの可読性が向上しました。ハンドブックのページは、統一された明るいテーマと暗いテーマを共有するようになり、`npx @mcptoolshop/escape-the-valley`はv1.3.5バイナリを起動します。

**1.3.4** — XRPL Testnetのワイプ処理によって、古いセーブデータが`FAIL`に変換されることはありません。代わりに、Testnetがリセットされた場合、`trail ledger proof`が`INCONCLUSIVE`を報告し、不足しているアカウントの名前を表示します（ただし、独自の計算またはメモが一致しないセーブデータは、引き続き`FAIL`を報告します）。また、`trail ledger reconcile` / `trail ledger wallet`は、リトライするのではなく、リセットを説明します。従来のCLIキャンププロンプトでは、番号に加えて、アクション名と明確なプレフィックスを受け入れるようになりました（#22）、`trail status`は拡張された装備を表示します（#23、#106）、`escape_the_valley.cli`をインポートしても、インポート時に`stdio`が再構成されることはありません（#27、#105）、Linuxリリースバイナリは`ubuntu:22.04`でビルドされ、検証済みの`GLIBC <= 2.35`フロアを備えています。

**1.3.3** — 分岐点でセーブデータをロードすると、ゲームが中断された場所からキャンプに戻るので、再開したゲームは、一度も閉じなかったゲームと同じように進行します（#41）。すべての死亡は、原因とともに報告されるようになりました。これには、休憩中、狩り中、修理中、厳しい配給中、またはイベントによる負傷による死亡も含まれます。これらの情報は、トレイル台帳、統計、およびゲームマスターのメモリに記録されます（#42）。

**1.3.2** — `event_id`ごとのクールダウン（`N=4`）により、同じイベントの基本構造が、連続したターンまたはほぼ連続したターンで繰り返されることがなくなります（#21。1.3.1 → 1.3.2では、イベントの抽選が繰り返しの後に発生するように変更されているため、1.3.1でセーブされたゲームは、1.3.2にアップグレードした後、異なる展開になります。同じバージョン内では、同じシードと選択を行うと、同じゲームがプレイされます）。GMをオフにしたCLIの「結果」パネルは、最初に代替の概要を表示します（#20）、選択肢のヒントは、末尾の二重句読点を削除し、`1 mile remaining.`は単数形の文法を使用します。破損した`.trail/secrets.json`ファイルは、書き換え前に隔離されます（#31.7）。`THIRD_PARTY_NOTICES*.txt`と`trail licenses`の出力は、すべてのプラットフォームでLFに正規化され、CIは、ダウンロードされたpython-build-standaloneアーカイブに対して、バンドルされたライセンスの整合性を検証します（#31.1、#31.2、#31.3、#31.5）。

**1.3.1** — CLIで実行するゲーム（`trail new` / `trail continue`）では、TUIと同様に、メモリカードと標準的な死亡原因が出力されるようになりました（`trail stats`、トレイル台帳の死亡日数、およびGMのメモが両方のモードで機能します）。TUIの「荷物を放棄」機能では、実際に放棄された荷物が報告されます。分岐ルートのプロンプトでは、馬車のメンテナンスターンまたは安全弁のクールダウンが消費されなくなりました。同じシードでリプレイを実行すると、異なる`run_id`がXRPLのメモに生成されます。GitHubリリース/`npx`バイナリには、`xrpl-py`がバンドルされています。Windowsのパイプド出力（`cp1252`）では、Richのボックス描画文字によってクラッシュが発生しなくなりました（#19）。

**1.3.0** — 実際に到達できる4つのエンディング（耐候性を含む）。馬車は、ゲーム全体ではなく、脅威です。初期の冬は、特定の年を遅らせます。砂漠の浅瀬は、砂地から離れています。狩りの際、誰が怪我をしたかが表示されます。`npx @mcptoolshop/escape-the-valley`は、v1.3.0バイナリを起動します（以前は、死んだv1.1.1 GitHubアーティファクトに引っかかっていました）。

**1.2.1** — PyPIホイールが実際にアップロードされます（Metadata-Version 2.3）。1.2.0と同じ製品です。

**1.2.0** — GitHubリリースバイナリが起動します（イベントライブラリとスタイルシートがバンドルされています。スモークアサートは、`--help`と200個以上のイベントを検証します）。`trail ledger proof`がロードされたセーブデータを監査します。TUIには、シード/ドクトリン/ひねり/士気が表示されます。`c`はペースを切り替えます。台帳メニューの`R`は、このセーブの証拠を表示します。HUDは、80×24および120×30の解像度で読みやすくなっています。

**1.1.1** — `pip install "escape-the-valley[voice]"`が実際にインストールされます（追加のパッケージが、未公開のパッケージにピン留めされていました）。PyInstallerバイナリは、音声の追加パッケージを読み込みません。

**1.1.0** — ストリーミングナレーション、段階的なエンディング、負傷を引き起こすイベント、台帳上の和解の証拠、ゲームのアーティファクト。

v1.1.0とv1.1.1のGitHubリリースに添付されているバイナリは起動しません（フリーズされたエントリポイントにある相対インポート）。代わりに、`pip install escape-the-valley`またはv1.2.0+ GitHubバイナリ/`npx`ランチャーを使用してください。

## クイックスタート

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

## 遊び方

各ターンで、キャンプからアクションを選択します。

| アクション | その効果 |
|--------|-------------|
| **Travel** | 谷の出口に向かって移動します。食料と水を消費します。故障とイベントのリスクがあります。 |
| **Rest** | パーティーを回復させ、士気を回復させます。物資を消費しますが、進行はありません。 |
| **Hunt** | 弾薬を消費して、食料を入手する機会を得ます。森林地帯と平原で効果的です。 |
| **Repair** | スペアパーツを消費して、馬車を修理します。生存に不可欠です。 |

**イベント**は、旅を中断し、選択肢（A/B/C）を提示します。慎重な選択肢はより安全ですが、時間がかかります。大胆な選択肢はより速いですが、リスクがあります。常に正しい答えはありません。

**馬車はすべてです。** 馬車が故障し、スペアパーツがない場合、ゲームは終了します。馬車の状態を半分以上に保ち、一時的な故障耐性を得るために、メンテナンスウィンドウ（休憩してから修理）を実施してください。

**ペース**は、速度と安全性のバランスを制御します。デフォルトは「安定」です。速いペースは、より多くの距離を移動しますが、より多くの物資を消費し、馬車の故障を早めます。

**安全弁**（厳しい配給、緊急修理、荷物の放棄）は、緊急時に使用できます。これらには副作用とクールダウンがあり、戦略ではなく、最後の手段です。

より詳細なヒントについては、[サバイバルガイド](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/survival-guide/)を参照してください。

## GMプロファイル

AIナレーターは、ゲームのメカニクスではなく、トーンを決定します。3つのプロファイルすべてで、同じゲームがプレイされます。

- **Chronicler** - 現実的で、実用的、必要最低限。民話は最小限。何が起こったかを報告する。
- **Fireside** - 深刻な焚き火の語り手。微妙な不気味な瞬間。デフォルト設定。
- **Lantern-Bearer** - 不気味で境界線上にありながら、それでも結果に根ざしている。奇妙なもの。

設定：`--gm-profile`：`trail tui --gm-profile lantern`

## 補給品

ゲームは、2つのカテゴリにわたって12種類の資源を追跡します。

**消耗品：** 食料、水、薪、医薬品、塩、弾薬、ランタンオイル、布

**装備：** 部品、ロープ、道具、ブーツ

5つの主要な補給品（食料、水、医薬品、弾薬、部品）が最も重要です。薪、塩、ランタンオイル、布などの追加の補給品は、ゲームに深みを与えます。薪は夜のキャンプの燃料となり、塩は食料の腐敗を防ぎ、ランタンオイルは夜間の安全な移動を可能にし、布は装備や荷車のカバーを補修します。

## Ledger Backpack（オプション）

このLedger Backpackは、5つの主要な補給品（食料、水、医薬品、弾薬、部品）を、XRPL Testnet上のトークンとして追跡します。すべての町のチェックポイントで、その地域の情報がオンチェーンに記録されます。ゲームの最後に、あなたのtrail台帳には、誰でもTestnetで確認できるトランザクションIDが含まれます。ただし、これは次のリセットまでです。Testnetは時々リセットされ、その結果、すべてのアカウントが削除されます。リセット後、古いセーブデータ上の`trail ledger proof`は、INCONCLUSIVEを報告し、失われたアカウントの名前を表示します。リセットだけでは、決してFAILを報告することはありません（[ハンドブック](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/xrpl-ledger/#when-the-testnet-is-reset)を参照）。

完全にオプションです。これをオフにしても、ゲームのプレイは同じです（デフォルト設定）。TUIのLメニューから、またはCLIから有効にしてください。

```bash
trail ledger enable
trail ledger status
trail ledger reconcile  # retry failed settlements
trail ledger proof      # PASS / FAIL / INCONCLUSIVE on this save
```

TUIでは、**L**を押すと台帳メニューが開きます。バックパックを装備している状態で、**R**を押すと、このセーブデータが検証されます（同じ結果になります）。休憩は行いません。

`npx` / GitHub リリースバイナリに同梱されています。`pip`インストールの場合、`pip install "escape-the-valley[xrpl]"`（または`pip install -e ".[xrpl]"`）を実行して、`xrpl-py`の依存関係を解決してください。

## コマンド

| コマンド | 説明 |
|---------|-------------|
| `trail tui` | フルスクリーンでTextual UIを起動します |
| `trail new` | 新しいゲームを開始します（従来のCLIモード） |
| `trail play` | 保存されたゲームを続行します（従来のCLIモード） |
| `trail status` | パーティー、荷車、補給品を表示します |
| `trail journal` | 最近のジャーナルエントリを表示します |
| `trail self-check` | ゲーム環境の状態を確認します |
| `trail version` | バージョンを表示します |
| `trail licenses` | ライセンスとサードパーティの注意事項を表示します（または`trail --licenses`を表示します） |
| `trail ledger status` | バックパックの状態を表示します |
| `trail ledger enable` | XRPLバックパックを有効にします |
| `trail ledger disable` | XRPLバックパックを無効にします |
| `trail ledger settle` | チェックポイントを手動で解決します |
| `trail ledger reconcile` | 失敗した解決を再試行します |
| `trail ledger proof` | ロードされたセーブデータを検証します（PASS/FAIL/INCONCLUSIVE） |
| `trail ledger wallet` | ウォレットの詳細を表示します |
| `trail stats` | ゲームの統計情報とメモカードを表示します（`--json`、`--gm`をサポート） |
| `trail postcard` | ゲーム終了時のポストカードを印刷します（`--save`をサポート） |
| `trail parcel send <addr> <supply> <amount>` | 他のプレイヤーに補給品を送ります |
| `trail parcel list` | 受信した荷物のリストを表示します |
| `trail parcel accept <id>` | 保留中の荷物を受け取ります |
| `trail parcel sent` | 送信した荷物のリストを表示します |
| `trail wallet share` | 取引のためにウォレットアドレスを印刷します |

## 警告表示

デフォルトでは、ゲームは詳細な警告を表示して、新しいプレイヤーが危険を早期に発見できるようにします。経験豊富なプレイヤーは、最小限のモードに切り替えることができます。このモードでは、崖っぷちの警告（最後の瞬間、重大な脅威）のみが表示されます。

```bash
trail tui --callouts minimal
trail new --callouts minimal
```

## トラブルシューティング

**何か問題がある場合は、最初に`trail self-check`を実行してください。** これにより、Ollamaにアクセスできるかどうか、セーブデータがロードされるかどうか、およびどのモデルがインストールされているかが報告されます。一般的な問題とその解決方法：

| 症状 | 原因 | 解決策 |
|---------|-------|-----|
| **Generic / no narration** | Ollamaが実行されていない（GMはオプションであり、デフォルトに戻るため、ゲームが完全に動作しなくなることはありません） | Ollama（`ollama serve`）を開始するか、`--gm-off`を使用して決定的にプレイします。`trail self-check`を実行して確認します。 |
| **台帳が保留中/解決に失敗しました** | XRPL Testnetはパブリックテストネットワークであり、時々不安定です | `trail ledger reconcile`は、失敗した解決を再試行します。ネットワークが回復したら、もう一度実行してください。いずれの場合も、補給品はローカルで正しく表示されます。 |
| **「XRPL Testnet上にありません」** | Testnetがリセットされ、その中のすべてのアカウントが削除されました | セーブデータに問題はありません。補給品はローカルで正しく表示されます。検証では、INCONCLUSIVEが読み取られ、解決は古いアカウントでは解決できません。 |
| **Save won't resume** | 異なる作業ディレクトリから起動したか、`.trail/run.json`が書き込み中に途中で中断されました | ゲームを開始したフォルダーにいることを確認してください（セーブデータは`.trail/run.json`に保存されます）。破損している場合、エンジンは`.trail/run.json.corrupt-<timestamp>`を隔離してから拒否します。バックアップから復元するか、シードから新しいゲームを開始してください。 |

最初のナレーションターンでは、モデルがロードされ、10〜30秒かかる場合があります。これは正常であり、フリーズではありません。詳細については、[トラブルシューティングハンドブック](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/troubleshooting/)を参照してください。

## 要件

- **PyPI（`pip install escape-the-valley`）：** Python 3.11+（オプションの`[xrpl]`または`[voice]`の追加機能）
- **スタンドアロン / npmランチャー（`npx @mcptoolshop/escape-the-valley`）：** Node.js 18+（事前に構築されたGitHubリリースバイナリを、`xrpl-py`とともにダウンロードします。Pythonのインストールは必要ありませんが、`--voice`には`pip`のインストールが必要です）
- **Ollama**（オプション、ローカルAIナレーション）

## セキュリティ

テレメトリーはありません。アカウントもありません。GMナレーションはデフォルトでオンになっています（ローカルのOllamaへのHTTP）。`--gm-off`を渡すと無効になります。XRPLは、`trail ledger enable`（Testnetのみ）になるまでオフになっています。音声はオプトイン（`--voice`）です。完全な脅威モデルについては、[SECURITY.md](SECURITY.md)を参照してください。

## ライセンス

MIT - `trail licenses`（または`trail --licenses`）を実行して、ゲームのライセンスとサードパーティの依存関係の注意事項を表示します（各GitHubリリースにも添付されており、プラットフォームごとに1つのファイルがあります：`THIRD_PARTY_NOTICES-<os>-<arch>.txt`）。

作成者：<a href="https://mcp-tool-shop.github.io/">MCP Tool Shop</a>
