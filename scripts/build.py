#!/usr/bin/env python3
"""生成整站静态页面（只用标准库）。

为什么要有这一步：每种语言是各自独立的 URL（/ 与 /zh/），文案直接写在 HTML 里，爬虫不用跑 JS
就能读到；hreflang / canonical / sitemap / 结构化数据也由这里统一生成，不会各写一份再碰巧一致。

源文件：
  src/i18n.json        中英文案字典（唯一的文案来源）
  src/defs.html        页面顶部的 SVG 滤镜 / 符号定义
  src/hero.html        首页首屏
  src/sections/*.html  各功能区块，首页和落地页共用
  assets/site.css|js   所有页面共用的样式与脚本（手写，不是生成物）

输出（都是生成物，不要手改）：
  index.html, zh/index.html                       首页
  <slug>/index.html, zh/<slug>/index.html         功能落地页
  404.html, sitemap.xml, robots.txt
  scripts/lastmod.json                            各页内容哈希与最后修改日期（sitemap lastmod / dateModified 的来源，需提交）

用法：python3 scripts/build.py      （改了 src/ 或本脚本后重跑，再一起提交）
上线到自定义域名时，只需改下面的 SITE_URL。
"""
import datetime
import hashlib
import html
import json
import os
import pathlib
import re
import struct

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src"

# ===== 站点常量（单一来源）=====
SITE_URL = "https://river-ranx.github.io/folio-web/"  # 必须以 / 结尾；换自定义域名只改这一行
PRO_URL = "https://github.com/river-ranx/folio-web/releases/latest/download/Folio-Pro.zip"
# Folio Pro 直装包：GitHub Release 最新版的固定文件名资产，发新版时保持资产名 Folio-Pro.zip 即可
OG_SIZE = (1200, 630)
LASTMOD_FILE = ROOT / "scripts" / "lastmod.json"  # 每个页面最后一次内容变化的日期（sitemap 和 dateModified 共用）
LASTMOD_TOKEN = "@@LASTMOD@@"

LANGS = {  # 代码 → (html lang, hreflang, og:locale, URL 前缀, 菜单里显示的名字)
    "en": ("en", "en", "en_US", "", "English"),
    "zh": ("zh-CN", "zh-CN", "zh_CN", "zh/", "中文"),
}

# 功能落地页：slug → 复用首页的哪些区块、挑哪几条 FAQ、分享图用哪张截图（og=assets/landings/ 下的 PNG 名，
# og_alt=该截图的 alt 文案键）。分享图由 scripts/build-images.py 按这里的配置生成。
LANDINGS = {
    "ai-agents": dict(sections=["agents", "ask"], faq=[1, 6, 4, 7], og="10-agent-terminal", og_alt="pro.shot1.alt"),
    "markdown-editor": dict(sections=["markdown", "history"], faq=[1, 3, 6, 7], og="04-markdown", og_alt="split.md.alt"),
    "office-editor": dict(sections=["office", "history"], faq=[1, 3, 4, 7], og="05-word", og_alt="split.office.alt"),
    "pdf-toolbox": dict(sections=["pdf"], faq=[1, 3, 6, 7], og="05-pdf", og_alt="split.pdf.alt"),
}

I18N = json.loads((SRC / "i18n.json").read_text(encoding="utf-8"))
SECTIONS = {p.stem: p.read_text(encoding="utf-8") for p in (SRC / "sections").glob("*.html")}
DEFS = (SRC / "defs.html").read_text(encoding="utf-8")
HERO = (SRC / "hero.html").read_text(encoding="utf-8")


# ===== URL 工具 =====
def og_path(slug: str) -> str:
    """分享图相对站点根的路径：首页一张，每个落地页各一张。"""
    return f"assets/og-{slug}.jpg" if slug else "assets/og-image.jpg"


def og_alt(slug: str, d: dict) -> str:
    return d[LANDINGS[slug]["og_alt"]] if slug else d["hero.shot.alt"]


def page_dir(lang: str, slug: str) -> str:
    """页面所在目录（相对站点根，不带首尾斜杠）。"""
    return (LANGS[lang][3] + (slug + "/" if slug else "")).rstrip("/")


def abs_url(lang: str, slug: str) -> str:
    d = page_dir(lang, slug)
    return SITE_URL + (d + "/" if d else "")


def rel_href(from_dir: str, to_dir: str) -> str:
    """从 from_dir 页面到 to_dir 页面的相对链接（目录形式，以 / 结尾）。"""
    rel = os.path.relpath(to_dir or ".", from_dir or ".")
    return "./" if rel == "." else rel + "/"


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def attr(s: str) -> str:
    return html.escape(s, quote=True)


# ===== 图片 =====
def png_size(path: pathlib.Path) -> tuple[int, int]:
    with open(path, "rb") as f:
        head = f.read(24)
    return struct.unpack(">II", head[16:24])


IMG_RE = re.compile(r"<img\b[^>]*>")
ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')


def render_img(tag: str, d: dict, root: str) -> str:
    attrs = dict(ATTR_RE.findall(tag))
    alt_key = attrs.pop("data-i18n-alt", None)
    if alt_key:
        attrs["alt"] = d[alt_key]
    src = attrs["src"]
    m = re.match(r"assets/(landings|welcome)/([\w-]+)\.png$", src)
    out = {}
    for k, v in attrs.items():
        if k in ("src", "loading"):
            continue
        out[k] = v
    if m:
        folder, name = m.groups()
        w, h = png_size(ROOT / "assets" / folder / f"{name}.png")
        base = f"{root}assets/{folder}/{name}"
        is_hero = name == "folio-welcome"  # 首屏的图：不懒加载，并提高优先级
        sizes = "(max-width: 1100px) 94vw, 1024px" if is_hero or folder == "welcome" or name == "10-agent-terminal" \
            else "(max-width: 900px) 92vw, 560px"
        out = {"src": f"{base}-1000.webp", "srcset": f"{base}-1000.webp 1000w, {base}.webp 2000w",
               "sizes": sizes, "width": str(w), "height": str(h), **out}
        out.update({"loading": "eager", "fetchpriority": "high"} if is_hero else {"loading": "lazy"})
        out["decoding"] = "async"
    else:
        out = {"src": root + src, **out}
        if "width" not in out:
            out["width"] = out["height"] = "256"  # app-icon.png 256×256
    order = ["src", "srcset", "sizes", "alt", "class", "width", "height", "loading", "fetchpriority", "decoding"]
    keys = [k for k in order if k in out] + [k for k in out if k not in order]
    return "<img " + " ".join(f'{k}="{attr(out[k])}"' for k in keys) + ">"


# ===== 区块本地化 =====
I18N_RE = re.compile(r'<(\w+)([^>]*?\sdata-i18n="([^"]+)"[^>]*)>([^<]*)</\1>')
PRO_A_RE = re.compile(r'<a\b[^>]*\sdata-pro\b[^>]*>')


def localize(src: str, d: dict, root: str) -> str:
    def text(m):
        tag, attrs, key = m.group(1), m.group(2), m.group(3)
        if key not in d:
            raise KeyError(f"文案缺少键 {key}")
        return f"<{tag}{attrs.replace(f' data-i18n={chr(34)}{key}{chr(34)}', '')}>{esc(d[key])}</{tag}>"

    src = I18N_RE.sub(text, src)
    src = IMG_RE.sub(lambda m: render_img(m.group(0), d, root), src)

    def pro(m):  # 下载按钮：静态写好直链，不再靠 JS 改 href；直链下载不需要新标签页
        a = m.group(0)
        a = re.sub(r'\shref="[^"]*"', f' href="{PRO_URL}"', a)
        a = re.sub(r'\s(data-pro|target="_blank"|rel="noopener")', "", a)
        return a

    src = PRO_A_RE.sub(pro, src)

    # formats 跑马灯：两份拼起来做无缝循环
    if "<!-- Filled by JS" in src:
        chips = "".join(f'<span class="format-chip">{esc(n)}</span>' for n in d["formats.list"] * 2)
        src = re.sub(r"<!-- Filled by JS[^>]*-->", chips, src)

    leftover = re.findall(r'data-i18n[\w-]*="[^"]*"', src)
    if leftover:
        raise ValueError(f"还有没替换的文案标记: {leftover[:3]}")
    return src


PAGE_LINK_RE = re.compile(r"<!-- page-link:([\w-]+) -->")


def resolve_page_links(src: str, lang: str, cur_dir: str, d: dict, enabled: bool) -> str:
    """区块里的 <!-- page-link:slug --> 占位：首页换成指向该落地页的链接，落地页上直接去掉。"""
    def link(m):
        if not enabled:
            return ""
        slug = m.group(1)
        return f'<a class="text-link" href="{rel_href(cur_dir, page_dir(lang, slug))}">{esc(d[f"page.{slug}.nav"])}<span aria-hidden="true"> →</span></a>'
    return PAGE_LINK_RE.sub(link, src)


FAQ_ITEM_RE = re.compile(r'<div class="faq-item reveal">.*?<p data-i18n="faq\.a(\d+)">.*?</p>\s*</div>\s*</div>', re.S)


def faq_section(only: list[int] | None) -> str:
    """FAQ 区块：可只保留指定的几条；并补上 aria-controls / aria-labelledby。"""
    src = SECTIONS["faq"]
    items = {int(m.group(1)): m.group(0) for m in FAQ_ITEM_RE.finditer(src)}
    keep = only or sorted(items)
    body = []
    for n in keep:
        it = items[n]
        it = it.replace('<button class="faq-q"', f'<button class="faq-q" id="faq-q{n}" aria-controls="faq-a{n}"', 1)
        it = it.replace('<div class="faq-a" role="region"', f'<div class="faq-a" id="faq-a{n}" role="region" aria-labelledby="faq-q{n}"', 1)
        body.append(it)
    start = src.index('<div class="faq-list">') + len('<div class="faq-list">')
    end = src.index("</div>\n      </div>\n    </section>")
    return src[:start] + "\n          " + "\n          ".join(body) + "\n        " + src[end:]


# ===== 页面外壳 =====
def head_script(zh_home: str | None) -> str:
    """首屏前执行：加 .js / 深色类；首页按已存选择或浏览器语言偏好跳到中文版（爬虫是英文，不受影响）。"""
    redirect = ""
    if zh_home:
        redirect = (
            "var s=localStorage.getItem('lang'),w=s==='zh'||s==='en'?s:null;"
            "if(!w){var p=navigator.languages&&navigator.languages.length?navigator.languages:[navigator.language||''];"
            "for(var i=0;i<p.length;i++){var b=String(p[i]).toLowerCase().split('-')[0];if(b==='zh'||b==='en'){w=b;break;}}}"
            # file:// 没有「目录默认首页」，直接跳目录会落到目录列表页，要补 index.html（线上 URL 不变）
            f"if(w==='zh')location.replace('{zh_home}'+(location.protocol==='file:'?'index.html':'')+location.hash);"
        )
    return ("(function(){var d=document.documentElement;d.classList.add('js');"
            "try{if(localStorage.getItem('theme')==='dark')d.classList.add('dark');" + redirect + "}catch(e){}})();")


def json_ld(data: dict) -> str:
    s = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return '<script type="application/ld+json">' + s.replace("</", "<\\/") + "</script>"


def build_graph(lang: str, slug: str, d: dict, title: str, desc: str, faq_nums: list[int]) -> list[dict]:
    url = abs_url(lang, slug)
    home = abs_url(lang, "")
    in_lang = LANGS[lang][1]
    app = {
        "@type": "SoftwareApplication",
        "@id": SITE_URL + "#app",
        "name": "Folio Pro",
        "applicationCategory": "ProductivityApplication",
        "operatingSystem": "macOS 15+",
        "softwareRequirements": "macOS 15 or later, Apple Silicon (M-series)",
        "description": I18N[lang]["document.description"],
        "url": home,
        "downloadUrl": PRO_URL,
        "image": SITE_URL + og_path(""),
        "screenshot": SITE_URL + og_path(slug),
        "featureList": d["schema.features"],
        "inLanguage": in_lang,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }
    graph = [
        {"@type": "WebSite", "@id": SITE_URL + "#site", "name": "Folio", "url": home, "inLanguage": in_lang},
        app,
        {"@type": "WebPage", "@id": url + "#page", "url": url, "name": title, "description": desc,
         "inLanguage": in_lang, "dateModified": LASTMOD_TOKEN,
         "isPartOf": {"@id": SITE_URL + "#site"}, "about": {"@id": SITE_URL + "#app"}},
    ]
    if slug:
        graph.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": d["nav.home"], "item": home},
            {"@type": "ListItem", "position": 2, "name": d[f"page.{slug}.nav"], "item": url},
        ]})
    if faq_nums:
        graph.append({"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": d[f"faq.q{n}"],
             "acceptedAnswer": {"@type": "Answer", "text": d[f"faq.a{n}"]}} for n in faq_nums]})
    return graph


def render_page(lang: str, slug: str | None, *, noindex: bool = False, abs_root: bool = False) -> str:
    """slug: ''=首页，落地页 slug，None=404。"""
    d = I18N[lang]
    html_lang, _, og_locale, _, _ = LANGS[lang]
    is_404 = slug is None
    cur_dir = "" if is_404 else page_dir(lang, slug)
    root = SITE_URL if abs_root else "../" * (cur_dir.count("/") + 1 if cur_dir else 0)
    home_dir = LANGS[lang][3].rstrip("/")

    def href_to(to_dir: str) -> str:  # 404 页可能在任意路径下被打开，只能用绝对链接
        return SITE_URL + (to_dir + "/" if to_dir else "") if abs_root else rel_href(cur_dir, to_dir)

    home_href = href_to(home_dir)

    def nav_href(to: str) -> str:  # to 形如 "zh/pdf-toolbox" 或 "zh#faq"
        path, _, frag = to.partition("#")
        return href_to(path) + ("#" + frag if frag else "")

    # 标题 / 描述
    if is_404:
        title, desc = d["notfound.h1"] + " — Folio", d["notfound.p"]
    elif slug:
        title, desc = d[f"page.{slug}.title"], d[f"page.{slug}.description"]
    else:
        title, desc = d["document.title"], d["document.description"]

    faq_nums = [] if is_404 else (LANDINGS[slug]["faq"] if slug else list(range(1, 8)))

    # ---- <head> ----
    h = ['<!DOCTYPE html>']
    zh_home = (rel_href(cur_dir, LANGS["zh"][3].rstrip("/")) if (slug == "" and lang == "en") else None)
    h.append(f'<html lang="{html_lang}">')
    h.append("<head>")
    h.append('  <meta charset="UTF-8">')
    h.append('  <meta name="viewport" content="width=device-width, initial-scale=1.0">')
    h.append(f"  <script>{head_script(zh_home)}</script>")
    h.append(f"  <title>{esc(title)}</title>")
    h.append(f'  <meta name="description" content="{attr(desc)}">')
    if noindex:
        h.append('  <meta name="robots" content="noindex">')
    else:
        h.append('  <meta name="robots" content="index, follow, max-image-preview:large">')
        h.append(f'  <link rel="canonical" href="{abs_url(lang, slug)}">')
        for code, (_, hreflang, *_rest) in LANGS.items():
            h.append(f'  <link rel="alternate" hreflang="{hreflang}" href="{abs_url(code, slug)}">')
        h.append(f'  <link rel="alternate" hreflang="x-default" href="{abs_url("en", slug)}">')
        img_alt, img_url = og_alt(slug, d), SITE_URL + og_path(slug)
        og = [
            ("og:type", "website"), ("og:site_name", "Folio"), ("og:title", title), ("og:description", desc),
            ("og:url", abs_url(lang, slug)), ("og:image", img_url),
            ("og:image:width", str(OG_SIZE[0])), ("og:image:height", str(OG_SIZE[1])), ("og:image:alt", img_alt),
            ("og:locale", og_locale),
        ] + [("og:locale:alternate", LANGS[c][2]) for c in LANGS if c != lang]
        for k, v in og:
            h.append(f'  <meta property="{k}" content="{attr(v)}">')
        tw = [("twitter:card", "summary_large_image"), ("twitter:title", title), ("twitter:description", desc),
              ("twitter:image", img_url), ("twitter:image:alt", img_alt)]
        for k, v in tw:
            h.append(f'  <meta name="{k}" content="{attr(v)}">')
    h.append('  <meta name="theme-color" content="#FBF6EE" media="(prefers-color-scheme: light)">')
    h.append('  <meta name="theme-color" content="#0B0907" media="(prefers-color-scheme: dark)">')
    h.append('  <meta name="mobile-web-app-capable" content="yes">')
    h.append('  <meta name="apple-mobile-web-app-capable" content="yes">')
    h.append('  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">')
    h.append(f'  <link rel="icon" type="image/png" sizes="32x32" href="{root}assets/favicon-32.png">')
    h.append(f'  <link rel="icon" type="image/png" sizes="256x256" href="{root}assets/app-icon.png">')
    h.append(f'  <link rel="apple-touch-icon" sizes="180x180" href="{root}assets/icon-180.png">')
    for f in ("inter.woff2", "dm-serif-display-italic.woff2"):
        h.append(f'  <link rel="preload" href="{root}assets/fonts/{f}" as="font" type="font/woff2" crossorigin>')
    h.append(f'  <link rel="stylesheet" href="{root}assets/site.css">')
    if not noindex:
        h.append("  " + json_ld({"@context": "https://schema.org",
                                  "@graph": build_graph(lang, slug, d, title, desc, faq_nums)}))
    h.append("</head>")

    # ---- <body> ----
    b = ['<body class="loading">', DEFS.rstrip("\n")]
    # 导航直达各功能页（站内最强的一组内链）；FAQ 是首页锚点
    nav_links = [(page_dir(lang, s), d[f"page.{s}.nav"]) for s in LANDINGS] + [(f"{home_dir}#faq", d["nav.faq"])]
    brand_img = f'<img src="{root}assets/app-icon.png" alt="Folio" width="26" height="26">'
    b.append('  <nav class="navbar" aria-label="Main">')
    b.append('    <div class="navbar-inner">')
    b.append(f'      <a href="{home_href}" class="brand">{brand_img} Folio</a>')
    b.append('      <ul class="nav-links">')
    for to, label in nav_links:
        b.append(f'        <li><a href="{nav_href(to)}">{esc(label)}</a></li>')
    b.append("      </ul>")
    b.append('      <div class="nav-right">')
    if not is_404:
        b.append('        <div class="lang-switch" id="langSwitch">')
        b.append('          <button class="lang-trigger" type="button" aria-haspopup="menu" aria-expanded="false" onclick="toggleLangMenu(event)">')
        b.append('            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>')
        b.append(f'            <span id="langLabel">{esc(d["lang.label"])}</span>')
        b.append('            <svg class="caret" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>')
        b.append("          </button>")
        b.append('          <div class="lang-menu" id="langMenu">')
        for code in LANGS:
            href = href_to(page_dir(code, slug))
            cur = "true" if code == lang else "false"
            b.append(f'            <a href="{href}" hreflang="{LANGS[code][1]}" lang="{LANGS[code][0]}" data-lang="{code}" aria-current="{cur}">'
                     '<svg class="check" viewBox="0 0 24 24"><path d="M20 6L9 17l-5-5"/></svg>' + LANGS[code][4] + "</a>")
        b.append("          </div>")
        b.append("        </div>")
    b.append('        <button class="icon-btn" onclick="toggleTheme()" aria-label="Toggle theme">')
    b.append(THEME_ICONS)
    b.append("        </button>")
    b.append(f'        <a href="{PRO_URL}" class="nav-cta">{esc(d["nav.cta"])}</a>')
    b.append('        <button class="mobile-toggle" onclick="toggleMobileMenu()" aria-label="Menu">')
    b.append("          <span></span><span></span><span></span>")
    b.append("        </button>")
    b.append("      </div>")
    b.append("    </div>")
    b.append("  </nav>")
    b.append('  <div class="mobile-menu" id="mobileMenu">')
    for to, label in nav_links:
        b.append(f'    <a href="{nav_href(to)}" onclick="closeMobileMenu()">{esc(label)}</a>')
    b.append(f'    <a href="{PRO_URL}" onclick="closeMobileMenu()">{esc(d["nav.cta"])}</a>')
    b.append("  </div>")

    main = []
    if is_404:
        b.append(f'  <header class="notfound"><div class="container"><h1>{esc(d["notfound.h1"])}</h1>'
                 f'<p>{esc(d["notfound.p"])}</p><a class="btn btn-accent" href="{home_href}">{esc(d["notfound.cta"])}</a></div></header>')
    elif slug == "":
        b.append(localize(HERO, d, root))
        for name in ["pillars", "office", "pdf", "markdown", "agents", "ask", "epub", "code", "formats",
                     "themes", "history", "more"]:
            main.append(localize(resolve_page_links(SECTIONS[name], lang, cur_dir, d, True), d, root))
        main.append(localize(faq_section(None), d, root))
        main.append(localize(SECTIONS["cta"], d, root))
    else:
        cfg = LANDINGS[slug]
        b.append(page_head(slug, d))
        for name in cfg["sections"]:
            main.append(localize(resolve_page_links(SECTIONS[name], lang, cur_dir, d, False), d, root))
        main.append(related(lang, slug, cur_dir, d))
        main.append(localize(faq_section(cfg["faq"]), d, root))
        main.append(localize(SECTIONS["cta"], d, root))
    if main:
        b.append("  <main>\n" + "\n".join(main) + "\n  </main>")

    # footer
    b.append("  <footer>")
    b.append('    <div class="container-wide">')
    b.append('      <div class="footer-inner">')
    b.append(f'        <a href="{home_href}" class="brand"><img src="{root}assets/app-icon.png" alt="Folio" width="22" height="22"> Folio</a>')
    b.append(f'        <ul class="footer-links" aria-label="{attr(d["footer.nav"])}">')
    for s in LANDINGS:
        b.append(f'          <li><a href="{href_to(page_dir(lang, s))}">{esc(d[f"page.{s}.nav"])}</a></li>')
    b.append("        </ul>")
    b.append(f'        <span class="footer-copy">{esc(d["footer.copy"])}</span>')
    b.append("      </div>")
    b.append("    </div>")
    b.append("  </footer>")
    b.append(f'  <script src="{root}assets/site.js"></script>')
    b.append("</body>")
    b.append("</html>")
    return "\n".join(h + b) + "\n"


def page_head(slug: str, d: dict) -> str:
    k = f"page.{slug}."
    return f"""  <header class="page-head">
    <div class="container">
      <span class="eyebrow">{esc(d[k + "eyebrow"])}</span>
      <h1>{esc(d[k + "h1"])}</h1>
      <p class="page-lead">{esc(d[k + "lead"])}</p>
      <div class="page-head-cta">
        <a href="{PRO_URL}" class="btn btn-accent"><span>{esc(d["btn.pro"])}</span><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12l7 7 7-7"/></svg></a>
        <span class="pro-req">{esc(d["pro.req"])}</span>
      </div>
    </div>
  </header>"""


def related(lang: str, slug: str, cur_dir: str, d: dict) -> str:
    cards = [f'      <a class="related-card" href="{rel_href(cur_dir, LANGS[lang][3].rstrip("/"))}"><h3>{esc(d["nav.home"])}</h3>'
             f'<p>{esc(d["hero.subtitle"])}</p></a>']
    for s in LANDINGS:
        if s != slug:
            cards.append(f'      <a class="related-card" href="{rel_href(cur_dir, page_dir(lang, s))}">'
                         f'<h3>{esc(d[f"page.{s}.nav"])}</h3><p>{esc(d[f"page.{s}.card"])}</p></a>')
    return (f'    <section class="related"><div class="container">\n'
            f'      <div class="section-head reveal"><span class="eyebrow">{esc(d["related.eyebrow"])}</span>'
            f'<h2>{esc(d["related.h2"])}</h2></div>\n      <div class="related-grid">\n' + "\n".join(cards) +
            "\n      </div>\n    </div></section>")


THEME_ICONS = re.search(
    r'(\s*<svg class="icon-moon".*?</svg>\s*<svg class="icon-sun".*?</svg>)',
    (ROOT / "src" / "theme-icons.html").read_text(encoding="utf-8"), re.S).group(1).rstrip()


# ===== 输出 =====
def write(rel: str, content: str) -> None:
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    print(f"  {rel}  {len(content.encode()) // 1024} KB")


def load_lastmod() -> dict:
    return json.loads(LASTMOD_FILE.read_text(encoding="utf-8")) if LASTMOD_FILE.exists() else {}


def stamp(rel: str, content: str, manifest: dict) -> str:
    """内容（不含日期本身）相对上次构建变了，才把该页的「最后修改」更新为今天；没变就沿用旧日期。
    这样 sitemap 的 lastmod 和 dateModified 只反映真实变化，不会每次构建都全站刷新。"""
    digest = hashlib.sha256(content.encode()).hexdigest()
    entry = manifest.get(rel)
    if not entry or entry["hash"] != digest:
        entry = manifest[rel] = {"hash": digest, "date": datetime.date.today().isoformat()}
    return content.replace(LASTMOD_TOKEN, entry["date"])


def sitemap(manifest: dict) -> str:
    rows = []
    for slug in ["", *LANDINGS]:
        for lang in LANGS:
            links = "".join(
                f'<xhtml:link rel="alternate" hreflang="{LANGS[c][1]}" href="{abs_url(c, slug)}"/>' for c in LANGS)
            links += f'<xhtml:link rel="alternate" hreflang="x-default" href="{abs_url("en", slug)}"/>'
            lastmod = manifest[page_file(lang, slug)]["date"]
            rows.append(f"  <url><loc>{abs_url(lang, slug)}</loc><lastmod>{lastmod}</lastmod>{links}</url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
            + "\n".join(rows) + "\n</urlset>\n")


def page_file(lang: str, slug: str) -> str:
    d = page_dir(lang, slug)
    return (d + "/" if d else "") + "index.html"


def main() -> None:
    manifest = load_lastmod()
    for lang in LANGS:
        for slug in ["", *LANDINGS]:
            rel = page_file(lang, slug)
            write(rel, stamp(rel, render_page(lang, slug), manifest))
    write("404.html", render_page("en", None, noindex=True, abs_root=True))
    write("sitemap.xml", sitemap(manifest))
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n")
    LASTMOD_FILE.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
