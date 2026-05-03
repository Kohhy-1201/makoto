#!/usr/bin/env python3
"""
メルカリ販売用写真補正ツール
高品質な商品写真に仕上げるための自動補正スクリプト
"""

import argparse
import os
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter


SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif"}

# メルカリ推奨画像サイズ（最大辺）
MERCARI_MAX_SIZE = 1920


def auto_white_balance(img_bgr: np.ndarray) -> np.ndarray:
    """グレーワールド仮定に基づく自動ホワイトバランス補正"""
    result = img_bgr.astype(np.float32)
    avg_b = np.mean(result[:, :, 0])
    avg_g = np.mean(result[:, :, 1])
    avg_r = np.mean(result[:, :, 2])
    avg_gray = (avg_b + avg_g + avg_r) / 3.0

    result[:, :, 0] = np.clip(result[:, :, 0] * (avg_gray / avg_b), 0, 255)
    result[:, :, 1] = np.clip(result[:, :, 1] * (avg_gray / avg_g), 0, 255)
    result[:, :, 2] = np.clip(result[:, :, 2] * (avg_gray / avg_r), 0, 255)
    return result.astype(np.uint8)


def auto_levels(img_bgr: np.ndarray) -> np.ndarray:
    """各チャンネルのレベル補正（暗すぎ・明るすぎを自動調整）"""
    result = img_bgr.copy().astype(np.float32)
    for ch in range(3):
        channel = result[:, :, ch]
        p2, p98 = np.percentile(channel, (2, 98))
        if p98 > p2:
            result[:, :, ch] = np.clip((channel - p2) / (p98 - p2) * 255.0, 0, 255)
    return result.astype(np.uint8)


def apply_clahe(img_bgr: np.ndarray, clip_limit: float = 2.0) -> np.ndarray:
    """CLAHE（コントラスト制限付き適応ヒストグラム均等化）でローカルコントラスト強化"""
    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_channel)
    enhanced_lab = cv2.merge([l_enhanced, a_channel, b_channel])
    return cv2.cvtColor(enhanced_lab, cv2.COLOR_LAB2BGR)


def denoise(img_bgr: np.ndarray, strength: int = 6) -> np.ndarray:
    """ノイズ除去（ディテールを保ちながらザラつきを低減）"""
    return cv2.fastNlMeansDenoisingColored(img_bgr, None, strength, strength, 7, 21)


def unsharp_mask(img_bgr: np.ndarray, radius: float = 1.5, amount: float = 1.2) -> np.ndarray:
    """アンシャープマスクによるシャープネス強化"""
    blurred = cv2.GaussianBlur(img_bgr, (0, 0), radius)
    result = cv2.addWeighted(img_bgr, 1 + amount, blurred, -amount, 0)
    return np.clip(result, 0, 255).astype(np.uint8)


def enhance_saturation(img_bgr: np.ndarray, factor: float = 1.25) -> np.ndarray:
    """彩度強化（商品の色が鮮やかに見える）"""
    img_pil = Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
    enhancer = ImageEnhance.Color(img_pil)
    enhanced = enhancer.enhance(factor)
    return cv2.cvtColor(np.array(enhanced), cv2.COLOR_RGB2BGR)


def brighten_background(img_bgr: np.ndarray, threshold: int = 200) -> np.ndarray:
    """
    明るい背景（白背景・薄いグレー）をより白くする。
    商品部分には影響しないよう、明るいピクセルのみを対象とする。
    """
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    mask = gray > threshold
    result = img_bgr.astype(np.float32)

    # 背景部分をホワイトに近づける
    blend = 0.35
    result[mask] = result[mask] * (1 - blend) + 255 * blend
    return np.clip(result, 0, 255).astype(np.uint8)


def resize_for_mercari(img_bgr: np.ndarray, max_size: int = MERCARI_MAX_SIZE) -> np.ndarray:
    """メルカリ推奨サイズにリサイズ（縦横比を保持）"""
    h, w = img_bgr.shape[:2]
    if max(h, w) <= max_size:
        return img_bgr
    scale = max_size / max(h, w)
    new_w = int(w * scale)
    new_h = int(h * scale)
    return cv2.resize(img_bgr, (new_w, new_h), interpolation=cv2.INTER_LANCZOS4)


def enhance_photo(
    input_path: Path,
    output_path: Path,
    white_balance: bool = True,
    levels: bool = True,
    clahe: bool = True,
    noise_reduction: bool = True,
    sharpen: bool = True,
    saturation: float = 1.2,
    brighten_bg: bool = True,
    resize: bool = True,
    jpeg_quality: int = 95,
) -> bool:
    """
    1枚の写真に全補正を適用して保存する。

    Returns:
        True if successful, False otherwise.
    """
    try:
        img = cv2.imread(str(input_path))
        if img is None:
            print(f"  [エラー] 画像を読み込めませんでした: {input_path}")
            return False

        original_size = img.shape[:2]
        print(f"  元のサイズ: {original_size[1]}x{original_size[0]}px")

        # 1. ノイズ除去（先にやると後続処理の精度が上がる）
        if noise_reduction:
            img = denoise(img)

        # 2. ホワイトバランス補正
        if white_balance:
            img = auto_white_balance(img)

        # 3. レベル補正（露出の自動調整）
        if levels:
            img = auto_levels(img)

        # 4. ローカルコントラスト強化
        if clahe:
            img = apply_clahe(img)

        # 5. 背景の明るさを白に近づける
        if brighten_bg:
            img = brighten_background(img)

        # 6. 彩度強化
        if saturation != 1.0:
            img = enhance_saturation(img, saturation)

        # 7. シャープネス強化（最後に適用）
        if sharpen:
            img = unsharp_mask(img)

        # 8. メルカリ推奨サイズにリサイズ
        if resize:
            img = resize_for_mercari(img)

        # 保存
        output_path.parent.mkdir(parents=True, exist_ok=True)
        ext = output_path.suffix.lower()

        if ext in {".jpg", ".jpeg"}:
            cv2.imwrite(
                str(output_path),
                img,
                [
                    cv2.IMWRITE_JPEG_QUALITY, jpeg_quality,
                    cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444,
                ],
            )
        elif ext == ".png":
            cv2.imwrite(str(output_path), img, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        else:
            # その他の形式はJPEGとして保存
            output_path = output_path.with_suffix(".jpg")
            cv2.imwrite(str(output_path), img, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality])

        final_size = img.shape[:2]
        print(f"  補正後サイズ: {final_size[1]}x{final_size[0]}px")
        print(f"  保存先: {output_path}")
        return True

    except Exception as e:
        print(f"  [エラー] 処理中にエラーが発生しました: {e}")
        return False


def process_directory(
    input_dir: Path,
    output_dir: Path,
    **kwargs,
) -> tuple[int, int]:
    """
    ディレクトリ内の全画像を処理する。

    Returns:
        (成功件数, 失敗件数)
    """
    image_files = [
        f for f in input_dir.iterdir()
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
    ]

    if not image_files:
        print(f"対象の画像ファイルが見つかりませんでした: {input_dir}")
        return 0, 0

    image_files.sort()
    success_count = 0
    fail_count = 0

    print(f"処理対象: {len(image_files)}枚")
    print("-" * 50)

    for i, img_path in enumerate(image_files, 1):
        output_path = output_dir / img_path.name
        # PNG以外はJPEGに統一して高品質保存
        if output_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            output_path = output_path.with_suffix(".jpg")

        print(f"[{i}/{len(image_files)}] {img_path.name}")
        if enhance_photo(img_path, output_path, **kwargs):
            success_count += 1
        else:
            fail_count += 1
        print()

    return success_count, fail_count


def main():
    parser = argparse.ArgumentParser(
        description="メルカリ販売用写真を自動で高品質補正するツール",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  # 1枚の写真を補正
  python3 enhance_photos.py photo.jpg

  # フォルダ内の全写真をまとめて補正
  python3 enhance_photos.py ./photos/ --output ./enhanced/

  # ホワイトバランス補正なしでシャープネスのみ強化
  python3 enhance_photos.py photo.jpg --no-white-balance --saturation 1.0

  # 背景を白くしない（カラフルな背景の商品向け）
  python3 enhance_photos.py photo.jpg --no-brighten-bg
        """,
    )
    parser.add_argument("input", help="入力ファイルまたはディレクトリのパス")
    parser.add_argument(
        "--output", "-o",
        help="出力先パス（省略時: 入力と同じ場所に '_enhanced' を付けて保存）",
    )
    parser.add_argument("--no-white-balance", action="store_true", help="ホワイトバランス補正をスキップ")
    parser.add_argument("--no-levels", action="store_true", help="レベル補正をスキップ")
    parser.add_argument("--no-clahe", action="store_true", help="ローカルコントラスト強化をスキップ")
    parser.add_argument("--no-denoise", action="store_true", help="ノイズ除去をスキップ")
    parser.add_argument("--no-sharpen", action="store_true", help="シャープネス強化をスキップ")
    parser.add_argument("--no-brighten-bg", action="store_true", help="背景の白飛ばし補正をスキップ")
    parser.add_argument("--no-resize", action="store_true", help="リサイズをスキップ")
    parser.add_argument(
        "--saturation", type=float, default=1.2,
        help="彩度倍率（1.0=変更なし、デフォルト: 1.2）",
    )
    parser.add_argument(
        "--quality", type=int, default=95,
        help="JPEG保存品質（1-100、デフォルト: 95）",
    )

    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"エラー: 入力パスが見つかりません: {input_path}")
        sys.exit(1)

    enhance_kwargs = {
        "white_balance": not args.no_white_balance,
        "levels": not args.no_levels,
        "clahe": not args.no_clahe,
        "noise_reduction": not args.no_denoise,
        "sharpen": not args.no_sharpen,
        "saturation": args.saturation,
        "brighten_bg": not args.no_brighten_bg,
        "resize": not args.no_resize,
        "jpeg_quality": args.quality,
    }

    print("=" * 50)
    print("  メルカリ写真補正ツール")
    print("=" * 50)

    if input_path.is_file():
        if input_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            print(f"エラー: 非対応のファイル形式です: {input_path.suffix}")
            sys.exit(1)

        if args.output:
            output_path = Path(args.output)
        else:
            output_path = input_path.parent / (input_path.stem + "_enhanced" + input_path.suffix)

        print(f"入力: {input_path}")
        print()
        if enhance_photo(input_path, output_path, **enhance_kwargs):
            print("完了！補正が完了しました。")
        else:
            print("エラー: 補正に失敗しました。")
            sys.exit(1)

    elif input_path.is_dir():
        if args.output:
            output_dir = Path(args.output)
        else:
            output_dir = input_path.parent / (input_path.name + "_enhanced")

        print(f"入力ディレクトリ: {input_path}")
        print(f"出力ディレクトリ: {output_dir}")
        print()

        success, fail = process_directory(input_path, output_dir, **enhance_kwargs)

        print("=" * 50)
        print(f"完了！ 成功: {success}枚 / 失敗: {fail}枚")
        if fail > 0:
            sys.exit(1)

    else:
        print(f"エラー: 入力パスが無効です: {input_path}")
        sys.exit(1)


if __name__ == "__main__":
    main()
