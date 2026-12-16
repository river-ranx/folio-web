#!/usr/bin/env python3
"""由 assets/ 下的 PNG 原图生成网站实际使用的图片（原图保留，不被页面引用）。

输出：
  assets/**/<name>.webp         全尺寸 WebP（截图 2000px 宽，供 2x 屏）
  assets/**/<name>-1000.webp    1000px 宽版本，配合 srcset 给 1x 屏和手机
  assets/app-icon.png           8 位色 256px 图标（原图 16 位色，体积大）
  assets/icon-180.png           apple-touch-icon
  assets/favicon-32.png         标签页图标
  assets/og-image.jpg           首页社交分享图 1200×630（由 01-hero.png 居中裁切）
  assets/og-<slug>.jpg          各落地页的社交分享图（用哪张截图由 build.py 的 LANDINGS 决定）

用法：
    python3 -m pip install pillow
    python3 scripts/build-images.py
"""
import pathlib
import sys

from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build import LANDINGS, OG_SIZE, og_path  # 分享图的文件名和截图选择只在 build.py 里定义一次

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
SHOTS = sorted((ASSETS / "landings").glob("*.png")) + sorted((ASSETS / "welcome").glob("*.png"))
SKIP = {"01-hero"}  # 只用来做分享图，页面里不直接引用


def save_webp(img: Image.Image, dest: pathlib.Path, width: int) -> None:
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    img.save(dest, "WEBP", quality=82, method=6)
    print(f"  {dest.relative_to(ASSETS.parent)}  {dest.stat().st_size // 1024} KB")


def save_og(png: pathlib.Path, rel: str) -> None:
    """截图居中裁切成分享图比例。"""
    w, h = OG_SIZE
    img = Image.open(png).convert("RGB")
    ch = round(img.width * h / w)
    top = (img.height - ch) // 2
    dest = ASSETS.parent / rel
    img.crop((0, top, img.width, top + ch)).resize((w, h), Image.LANCZOS).save(
        dest, quality=84, optimize=True, progressive=True)
    print(f"  {rel}  {dest.stat().st_size // 1024} KB")


def main() -> None:
    for png in SHOTS:
        if png.stem in SKIP:
            continue
        img = Image.open(png).convert("RGBA")
        save_webp(img, png.with_suffix(".webp"), 2000)
        save_webp(img, png.with_name(png.stem + "-1000.webp"), 1000)

    icon = Image.open(ASSETS / "app-icon.png").convert("RGBA")  # 16 位色 → 8 位色，重存即可变小
    icon.resize((256, 256), Image.LANCZOS).save(ASSETS / "app-icon.png", optimize=True)
    icon.resize((180, 180), Image.LANCZOS).save(ASSETS / "icon-180.png", optimize=True)
    icon.resize((32, 32), Image.LANCZOS).save(ASSETS / "favicon-32.png", optimize=True)

    save_og(ASSETS / "landings" / "01-hero.png", og_path(""))
    for slug, cfg in LANDINGS.items():
        save_og(ASSETS / "landings" / f"{cfg['og']}.png", og_path(slug))
    print("done")


if __name__ == "__main__":
    main()
