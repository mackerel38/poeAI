# サードパーティのライセンス

Poe-AI 本体は GPL-3.0 ライセンス（`LICENSE`）です。
配布バイナリには以下のライブラリが同梱されており、それぞれのライセンス条件も適用されます。

## python-shogi — GPL-3.0-only

- 用途: 将棋の盤面・合法手の処理
- ライセンス文: `python-shogi-LICENSE`（GNU GENERAL PUBLIC LICENSE Version 3）
- **注意**: 配布バイナリは python-shogi を内包した結合物のため、GPL-3.0 の条件がバイナリ全体に及びます。そのため本リポジトリではエンジンのソースコードを公開し、GPL-3.0 の全文を同梱しています。Poe-AI 本体も GPL-3.0 で統一しているため、再配布する場合は GPL-3.0 の条件（ソースコードの提供とライセンス文の同梱）を守ってください。
- バージョン: 1.1.1

## ONNX Runtime — MIT

- 用途: 学習済みモデルの推論
- ライセンス文: `onnxruntime-LICENSE`、同梱コンポーネントの通知: `onnxruntime-ThirdPartyNotices.txt`
- バージョン: AVX2 版は 1.32.0、SSE42 版は 1.17.3

## NumPy — BSD

- 用途: 数値計算
- ライセンス文: `numpy-LICENSE.txt`
- バージョン: AVX2 版は 2.5.5、SSE42 版は 1.26.4

## PyInstaller — GPL（ブートローダー例外付き）

- 用途: 単体バイナリのビルド（ビルドツールとしてのみ使用し、配布物にソースコードは含まれません）
- PyInstaller のライセンスには、ビルドしたアプリケーションの配布を認める例外が含まれています。
