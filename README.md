# Poe-AI

v4 は、人間の指し手を模倣学習した将棋AIです。
強い手ではなく、人間ならどう指すかを予測して指します。

## 使い方

[Releases](../../releases) から OS に合った zip をダウンロードしてください。
zip 内の `models` フォルダは、バイナリと同じフォルダに置いたまま使ってください（離すと起動できません）。

### Windows

[ShogiGUI](https://shogigui.siganus.com/) を使用してください。

`AVX2` と書いてあるほうが高速なので、こちらを優先的に使ってください。ほとんどのPC で動くはずです。動かなければ `SSE42` と書いてある方を使ってください。

1. zip を展開する。
2. ShogiGUI のエンジン管理から、`Poe-AI_AVX2.exe` または `Poe-AI_SSE42.exe` を登録する。

### Linux

[ShogiHome](https://sunfish-shogi.github.io/shogihome/) を使用してください。

`AVX2` と書いてあるほうが高速なので、こちらを優先的に使ってください。ほとんどのPC で動くはずです。動かなければ `SSE42` と書いてある方を使ってください。

1. zip を展開し、展開後のフォルダ内でターミナルを起動して実行権限を付与する。

```bash
chmod +x Poe-AI_AVX2_linux
```

または

```bash
chmod +x Poe-AI_SSE42_linux
```

2. ShogiHome のエンジン設定から、実行権限を付与したバイナリを登録する。

### Mac

[ShogiHome](https://sunfish-shogi.github.io/shogihome/) を使用してください。

Apple Silicon の Mac は `arm64` と書いてある方を、Intel Mac は `x86_64` と書いてある方を使ってください。

1. zip を展開し、展開後のフォルダ内でターミナルを起動して実行権限を付与する。

```bash
chmod +x Poe-AI_Mac_arm64
xattr -dr com.apple.quarantine Poe-AI_Mac_arm64
```

または

```bash
chmod +x Poe-AI_Mac_x86_64
xattr -dr com.apple.quarantine Poe-AI_Mac_x86_64
```

2. ShogiHome のエンジン設定から、実行権限を付与したバイナリを登録する。

## エンジン設定

| 設定 | 概要 |
|---|---|
| **Level** (1–5) | 読みの深さ（MCTS シミュレーション数）。Lv.1 = モデルの直感のみ、Lv.2 = 40、Lv.3 = 160、Lv.4 = 640、Lv.5 = 2560。 |
| **Band** | どのレート帯の人間らしく指すか。下表参照。 |
| **Sampling** | オンにすると、同じ盤面でも違う手を指すようになる。 |
| **ValueScore** | オンだとモデルの価値推定を評価値として出す。ShogiHome の「期待勝率」タブ（勝率換算係数 600 のとき）にモデルの勝率そのものが表示される |
| **RateScore** | オンだと評価値欄に「選択率×10」を表示する（例：609 = その手を選ぶ確率 60.9%）。探索はせず最有力の手を指すようになる。ValueScore より優先される。 |

### Band の目安（指した側の Lishogi レート値で学習）

再現率は、その帯の人の実際の手をモデルの第一候補が当てた割合（テスト局面で測定）。

| Band | 学習データ | 再現率 |
|---|---|---|
| `1600+`（既定） | 352 万局面 | 52.9% |
| `~1400` | 55 万局面 | 47.0% |
| `1400-1600` | 332 万局面 | 52.3% |
| `1600-1800` | 204 万局面 | 52.0% |
| `1800-2000` | 89 万局面 | 51.5% |
| `2000+` | 25 万局面 | 48.4% |

## 学習データとライセンス

- 学習データの出典・フィルタ条件・帯の切り方は [`DATA.md`](DATA.md) を参照。
- Poe-AI は GPL-3.0 ライセンス（`LICENSE`）。
- 同梱ライブラリ（python-shogi は GPL-3.0、ONNX Runtime は MIT、NumPy は BSD）のライセンス詳細は [`THIRD-PARTY-LICENSES/README.md`](THIRD-PARTY-LICENSES/README.md) に記載。

## 未実装事項

- 入玉宣言・連続王手の千日手などの細かい終局処理は未対応。
