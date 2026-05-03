# makoto — メルカリ写真補正ツール

メルカリ販売用の商品写真を自動で高品質に仕上げるPythonスクリプトです。

## 適用される補正内容

| 補正 | 内容 |
|------|------|
| ノイズ除去 | ザラつきを除去しながらディテールを保持 |
| ホワイトバランス | 照明の色かぶりを自動補正 |
| レベル補正 | 暗すぎ・明るすぎを自動調整 |
| ローカルコントラスト強化 (CLAHE) | 細部のコントラストを均一に強調 |
| 背景の白飛ばし補正 | 白背景・薄いグレー背景をより白く |
| 彩度強化 | 商品の色を鮮やかに補正 |
| シャープネス強化 | アンシャープマスクで輪郭をシャープに |
| リサイズ | メルカリ推奨の最大1920pxに最適化 |

## セットアップ

```bash
pip install -r requirements.txt
```

## 使い方

### 1枚の写真を補正

```bash
python3 enhance_photos.py 商品写真.jpg
# → 商品写真_enhanced.jpg として保存
```

### 出力先を指定

```bash
python3 enhance_photos.py 商品写真.jpg -o 補正後.jpg
```

### フォルダ内の全写真をまとめて補正

```bash
python3 enhance_photos.py ./photos/
# → ./photos_enhanced/ フォルダに全枚保存
```

```bash
python3 enhance_photos.py ./photos/ --output ./enhanced/
```

## オプション

```
--output, -o          出力先パスを指定
--no-white-balance    ホワイトバランス補正をスキップ
--no-levels           レベル補正をスキップ
--no-clahe            ローカルコントラスト強化をスキップ
--no-denoise          ノイズ除去をスキップ
--no-sharpen          シャープネス強化をスキップ
--no-brighten-bg      背景の白飛ばし補正をスキップ（カラフルな背景向け）
--no-resize           リサイズをスキップ
--saturation FLOAT    彩度倍率（デフォルト: 1.2、1.0=変更なし）
--quality INT         JPEG保存品質（デフォルト: 95、最大: 100）
```

## 使用例

```bash
# カラフルな背景の商品（背景白飛ばしをスキップ）
python3 enhance_photos.py item.jpg --no-brighten-bg

# 彩度を上げずにシャープネスのみ適用
python3 enhance_photos.py item.jpg --saturation 1.0

# 最高画質で保存
python3 enhance_photos.py item.jpg --quality 100
```

## 対応フォーマット

JPEG / PNG / WebP / BMP / TIFF

## 依存ライブラリ

- [Pillow](https://pillow.readthedocs.io/)
- [NumPy](https://numpy.org/)
- [OpenCV](https://opencv.org/)
