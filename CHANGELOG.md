# Changelog

## v4.1.3 — 2026-12-10

- Linux 版で AVX2 非対応の CPU で起動直後に落ちる問題を修正（ビルド環境を manylinux に変更）

## v4.1.2 — 2026-12-10

- AVX2 非対応の CPU で起動直後に落ちる問題を修正（ビルド用 Python を x86-64-v2 ビルドに変更）

## v4.1.1 — 2026-12-10

- Linux/Mac 版 zip でバイナリに実行権限が付いておらず、解凍直後に起動できなかった問題を修正

## v4.1.0 — 2026-12-10

配布用の整備リリース。エンジンの指し手・設定に変更はない（`id name` のバージョン表示のみ v4.1.0）。

- 配布形を整備: `LICENSE`（GPL-3.0）・`DATA.md`（学習データの出典とフィルタ条件）・`THIRD-PARTY-LICENSES/`（同梱ライブラリのライセンス文）を追加
- zip を `Poe-AI/` 1フォルダに包み、解凍してそのままエンジン登録できる形にした
- Release を OS 別 zip に分けた: `Poe-AI-v4.1.0-windows.zip`（AVX2.exe / SSE42.exe）／`Poe-AI-v4.1.0-linux.zip`（AVX2 / SSE42 バイナリ）
- Windows 用 exe を GitHub Actions で自動ビルドするようにした（`.github/workflows/build.yml`）
- **ライセンス**: 当初 MIT を想定していたが、同梱する python-shogi が **GPL-3.0-only** のため、Poe-AI 全体を GPL-3.0 に統一した（詳細は `THIRD-PARTY-LICENSES/README.md`）

## v4.0.0 — 2026-12-10

学習方式を変更した。

- Poe-AI として命名。USI の `id name` を `Poe-AI v4.0.0` にした
- レート帯別モデル（5帯＋標準モデル）を `Band` オプションで切替可能にした（深さ Level × 帯の2軸）
- `ValueScore` オプションを追加（既定オン）。モデルの価値推定を評価値として出し、ShogiHome の「期待勝率」タブにモデルの勝率そのものが表示される
- `RateScore` オプション（選択率×10 を評価値として表示）を搭載
- CPU 対応処理別の Linux バイナリ（AVX2 / SSE42）と、ShogiGUI（Windows）用の Python 版を同梱
