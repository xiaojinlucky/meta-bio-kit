#!/usr/bin/env python3
"""核对离线工作台的内嵌展示配置（纯 Python 标准库，无第三方依赖）。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CONFIG_RX = re.compile(
    r'<script\b[^>]*\bid=["\']review-config["\'][^>]*>(.*?)</script>',
    re.S | re.I,
)
PROJECT_FIELDS = {
    "canonical_fn",
    "code_snippet",
    "source_method",
    "preview",
    "pdf",
    "source_pdf",
    "package",
}


def check_display_fields(item: dict) -> dict:
    bad = PROJECT_FIELDS & item.keys()
    if bad:
        fields = ", ".join(sorted(bad))
        raise ValueError(f"内嵌配置含项目端字段 {fields}")
    return item


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", nargs="+", type=Path, help="主工作台或轻量镜像 HTML")
    args = parser.parse_args()

    for path in args.html:
        text = path.read_text(encoding="utf-8")
        m = CONFIG_RX.search(text)
        if m is None or not m.group(1).strip():
            parser.exit(1, f"{path.name} 缺少内嵌展示配置\n")
        try:
            json.loads(m.group(1), object_hook=check_display_fields)
        except ValueError as error:
            parser.exit(1, f"{path.name} {error}\n")
        print(f"{path.name} 内嵌展示配置通过")


if __name__ == "__main__":
    main()
