#!/usr/bin/env python3
"""把已生成的审阅工作台 HTML 的双栏样式/联动脚本换成技能当前 assets/columns.css 与 columns.js。

用途：不重跑 01-03，直接给旧版 HTML 换上新阅读层；页面文字、图片、#review-config 与 am 运行时原样保留。
用法：python upgrade_workbench_html.py 旧.html 新_v2.html [--assets 技能/assets]
完成后自动重算 CSP script-src 的 sha256，并做读回校验；任一校验失败即非零退出。
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

STYLE_RX = re.compile(r"(<style[^>]*>)(.*?)(</style>)", re.S)
SCRIPT_RX = re.compile(r"(<script(?P<attrs>[^>]*)>)(?P<body>.*?)(</script>)", re.S)
META_RX = re.compile(r'<meta\b[^>]*http-equiv="Content-Security-Policy"[^>]*>', re.I)
IMG_RX = re.compile(r"data:image/[a-z+]+;base64,[A-Za-z0-9+/=]+")


def sha256_b64(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode()


def script_src(html: str) -> str:
    m = META_RX.search(html)
    if not m:
        fail("未找到 CSP meta")
    cm = re.search(r'content="([^"]*)"', m.group(0))
    dirs = [d.strip() for d in cm.group(1).split(";") if d.strip()]
    hit = [d for d in dirs if d.split()[0] == "script-src"]
    if len(hit) != 1:
        fail("CSP 中 script-src 不唯一")
    return hit[0]


def rewrite_csp(html: str, hashes: list[str]) -> str:
    """只在 CSP meta 的 content 内替换 script-src 的 sha256 取值，保留其它取值和其它指令。"""
    m = META_RX.search(html)
    if not m:
        fail("未找到 CSP meta")
    tag = m.group(0)
    cm = re.search(r'content="([^"]*)"', tag)
    if not cm:
        fail("CSP meta 缺 content")
    dirs = [d.strip() for d in cm.group(1).split(";") if d.strip()]
    idx = [i for i, d in enumerate(dirs) if d.split()[0] == "script-src"]
    if len(idx) != 1:
        fail("CSP 中 script-src 不唯一")
    i = idx[0]
    keep = [t for t in dirs[i].split()[1:] if not t.startswith("'sha256-")]
    dirs[i] = "script-src " + " ".join(keep + [f"'sha256-{h}'" for h in hashes])
    new_tag = tag[: cm.start(1)] + "; ".join(dirs) + tag[cm.end(1):]
    return html[: m.start()] + new_tag + html[m.end():]


def strip_layer(html: str) -> str:
    """去掉双栏样式块、联动脚本和 CSP meta 后的其余全文，升级前后必须逐字节相同。"""
    html = META_RX.sub("<meta CSP>", html, count=1)
    html = re.sub(r"<style[^>]*>(?:(?!</style>).)*#review-app\s?\{.*?</style>", "<style REVIEW>", html, count=1, flags=re.S)
    return re.sub(r"<script>(?:(?!</script>).)*getElementById\('review-config'\).*?</script>", "<script REVIEW>", html, count=1, flags=re.S)


def fail(msg: str) -> None:
    print("FAIL:", msg)
    sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--assets", default=str(Path(__file__).resolve().parent.parent / "assets"))
    a = ap.parse_args()

    src_bytes = Path(a.src).read_bytes()
    html = src_bytes.decode("utf-8")
    old = html  # 原地升级（src == dst）时也用内存里的旧版做读回比较
    css = Path(a.assets, "columns.css").read_text(encoding="utf-8")
    js = Path(a.assets, "columns.js").read_text(encoding="utf-8")
    if "</style" in css.lower() or "</script" in js.lower():
        fail("assets 内含闭合标签")

    # 1) 换样式：认 #review-app 规则所在的 <style>
    styles = [m for m in STYLE_RX.finditer(html) if "#review-app{" in m.group(2) or "#review-app {" in m.group(2)]
    if len(styles) != 1:
        fail(f"找到 {len(styles)} 个双栏样式块（应为 1）")
    m = styles[0]
    html = html[: m.start(2)] + css + html[m.end(2):]

    # 2) 换脚本：认读取 review-config 且操作 review-left 的内联脚本
    scripts = [m for m in SCRIPT_RX.finditer(html)
               if "application/json" not in m.group("attrs")
               and "getElementById('review-config')" in m.group("body")
               and "review-left" in m.group("body")]
    if len(scripts) != 1:
        fail(f"找到 {len(scripts)} 个双栏联动脚本（应为 1）")
    m = scripts[0]
    html = html[: m.start("body")] + js + html[m.end("body"):]

    # 3) 重算 CSP：所有非 JSON 内联脚本
    hashes = [sha256_b64(m.group("body")) for m in SCRIPT_RX.finditer(html)
              if "application/json" not in m.group("attrs") and not re.search(r"\bsrc=", m.group("attrs"))]
    html = rewrite_csp(html, hashes)

    Path(a.dst).write_bytes(html.encode("utf-8"))  # 保持原换行，不在 Windows 上改成 CRLF

    # 4) 读回校验：图片逐字节一致、review-config 一致、CSP 覆盖全部脚本
    new = Path(a.dst).read_bytes().decode("utf-8")
    if IMG_RX.findall(old) != IMG_RX.findall(new):
        fail("内嵌图片不一致")
    cfg = lambda s: re.search(r'<script id="review-config"[^>]*>(.*?)</script>', s, re.S).group(1)
    if cfg(old) != cfg(new):
        fail("#review-config 被改动")
    csp_now = script_src(new)
    if strip_layer(old) != strip_layer(new):
        fail("样式块、联动脚本与 CSP 以外的内容发生了变化")
    for m in SCRIPT_RX.finditer(new):
        if "application/json" in m.group("attrs"):
            continue
        if f"'sha256-{sha256_b64(m.group('body'))}'" not in csp_now:
            fail("CSP 未覆盖某个内联脚本")
    print(f"UPGRADED: {a.dst} | {len(new):,} B | images={len(IMG_RX.findall(new))} identical | review-config identical | CSP {len(hashes)} hashes OK")


if __name__ == "__main__":
    main()
