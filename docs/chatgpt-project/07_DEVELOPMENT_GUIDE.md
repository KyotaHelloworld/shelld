# 開発ガイド

## 準備と作業の正本

設定の導入は [README](../../README.md)、必要なツールは [技術構成](06_TECH_STACK.md) を参照。Mac の動作確認済み手順はまだない。

開発では [AGENTS.md](../../AGENTS.md) に従い、専用 branch / worktree を使用する。リポジトリのルートで次を実行し、現在の手順と着手可能な課題を確認する。

```sh
bd prime
bd ready --json
```

対象課題を読んで claim し、検証結果と完了理由も同じ課題へ記録する。発見した別課題は元課題へ関連付ける。コマンドの詳細は [生成 Beads skill](../../.agents/skills/beads/SKILL.md) が正本。`.agents/chats/` と `.agents/tasks/` は過去の記録として保持し、新しい進捗を追記しない。課題の claim / close は merge、push、端末変更、Dolt remote sync の許可にはならない。

## 変更と検証

共通設定は `common/`、シェル固有設定は `bash/` / `zsh/`、導入処理は `install/` に置く。生成 rc は編集先にしない。個人設定や秘密情報は Git に追加せず、[ignore 規則](../../.gitignore) の対象を確認する。

リポジトリのルートで `make verify` を実行すると、追跡済みと未無視の新規シェルファイルを対象に、Bash 用 ShellCheck の error と共通・Zsh 設定の `zsh -n` を確認する。Python 3、Git、Zsh、固定版 ShellCheck 0.11.0 が必要。ShellCheck は [公式リリース](https://github.com/koalaman/shellcheck/releases/tag/v0.11.0) から用意して PATH に置くか、`SHELLCHECK=/path/to/shellcheck make verify` で指定する。Zsh は `ZSH` で指定できる。必要なツールがない場合や版が異なる場合は失敗する。

GitHub の通常 PR では `Shell quality` job が `ubuntu-24.04` 上で同じ `make verify` と正常・違反・依存欠落の隔離 fixture を実行する。ShellCheck は公式 0.11.0 の配布物を SHA-256 で検証し、Zsh は Ubuntu 24.04 の固定版 5.9-6ubuntu2 package の SHA-256 を検証し、一時領域へ展開する。job は読取権限だけで秘密情報を使わない。PR の Checks または Actions の該当 run で PR head、検証された merge commit と結果を確認する。branch 保護の必須チェック設定は別途管理する。

同じ job で `python3 -m unittest discover -s test -p 'test_*.py' -v` を実行する。品質、復旧・再試行、goenv 更新、source パス、関数読込の合成テストを含み、Zsh を使うテストは上記の固定版を使う。

対象は `init.sh`、`common/`、`bash/`、`install/` の `.sh` を Bash として解析し、`init.sh`、`common/`、`zsh/` の `.sh` を Zsh で構文確認する。`test/` は fixture・デモとして対象外、`private/` は個人設定で対象外。[例外一覧](../../scripts/shellcheck-baseline.json) は現在空。内容の変更は固定ハッシュとの不一致として検証を失敗させる。対象ファイル内の ShellCheck 診断抑制指示も許可しない。構文検査はシェル設定を読み込まず、適用もしない。

文書だけの変更では相対リンクと差分を確認する。導入スクリプトを変えた場合の、端末を変更しない確認例:

```sh
make help
bash -n install/install.sh
bash -n install/change-shell.sh
bash install/install.sh --help
bash install/change-shell.sh --help
git diff --check
```

合成テストはリポジトリのルートから個別にも実行できる。Python 3 の標準ライブラリ、`/usr/bin/bash`、`/usr/bin/zsh` と、`/usr/bin` の基本コマンド（`dirname`、`cat`、`ln`、`mktemp`、`cmp`、`rm`、`uname`、`mv`、`tail`）が必要。回復・source パス・関数読込テストの Zsh は `ZSH=/absolute/path/to/zsh` で変更でき、指定した実行ファイルが使えない場合は失敗する。品質テストには上記の ShellCheck と Git も必要。

展開した Zsh の module が標準位置にない場合は、source パス・関数読込テストに `ZSH_MODULE_DIR=/absolute/path/to/zsh/modules` も指定する。CI は固定 package 内の module を指定する。

各テストは一時 HOME と専用 PATH を作り、アカウント・package manager 操作や `git`、`goenv` などを mock に置き換える。実 HOME、実アカウント、実 package manager、ネットワークは使わない。

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s test -p test_shell_recovery.py -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s test -p test_goenv_update.py -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s test -p test_init_source_location.py -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s test -p test_load_functions.py -v
```

実行挙動を変更した時は [既存監査](../audits/20260925-01-shell-switch/report.md) の方法を参考に、変更経路へ絞って確認する。シェル切替はコマンドをモックし、rc・起動・履歴は一時 HOME に隔離する。デモ群を一括実行して回帰テストの代わりにしない。

> [!CAUTION]
> `make apply-*` と `make change-shell-to-*` は実アカウントに作用する。構文確認や文書検証のためには実行しない。

## 失敗時の入口

- シェル導入・切替エラー、rc 復元、リポジトリ移動後の再適用: [README](../../README.md)。
- 設定読み込みの問題: [構成と実行順](04_ARCHITECTURE.md) に沿って共通・対象シェル・個人設定を切り分ける。
- Beads の解決先・手順の問題: `bd prime` と [生成 skill](../../.agents/skills/beads/SKILL.md) を確認し、既存 DB を再初期化しない。

Beads の生成統合ファイルは公式 CLI が所有する。DB や生成 hook を長期理解資料にコピーしない。
