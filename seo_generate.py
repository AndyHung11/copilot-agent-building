#!/usr/bin/env python3
"""Generate search metadata and a sitemap for the portal-linked experiences."""

import html
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
BASE = "https://andyhung11.github.io/copilot-agent-building/"
BEGIN = b"<!-- SEO-GENERATED-START -->"
END = b"<!-- SEO-GENERATED-END -->"
PAGES = {
    "index.html": (
        "Copilot Agent 互動體驗｜辦公大樓",
        "以辦公大樓互動體驗探索 Microsoft 365 Copilot Agent 的建立方式與應用情境。",
    ),
    "playground/index.html": (
        "Copilot Agent 互動體驗｜遊樂園",
        "以遊樂園互動體驗探索 Microsoft 365 Copilot Agent 的建立方式與應用情境。",
    ),
    "planet/index.html": (
        "Copilot Agent 互動體驗｜星球",
        "以星球互動體驗探索 Microsoft 365 Copilot Agent 的建立方式與應用情境。",
    ),
    "expo/index.html": (
        "Copilot Agent 互動體驗｜博覽會",
        "以博覽會互動體驗探索 Microsoft 365 Copilot Agent 的建立方式與應用情境。",
    ),
    "prebuilt-agent-map/index.html": (
        "Pre-built Agent 捷運路網圖｜Microsoft 365 Copilot",
        "透過互動捷運路網圖探索 Microsoft 365 Copilot 內建 Agent、能力與應用情境。",
    ),
    "agent-builder/index.html": (
        "Agent Builder 專屬助理藏寶圖｜Microsoft 365 Copilot",
        "循著互動藏寶圖認識 Microsoft 365 Copilot Agent Builder，探索建立專屬助理的步驟。",
    ),
}


def url(path):
    return BASE if path == "index.html" else BASE + path.removesuffix("index.html")


def translations(paths):
    entries = defaultdict(dict)
    for path in paths:
        match = re.fullmatch(r"(school/)?edm/(zh|cn|en)/(A\d{3})_[^/]+\.html", path)
        if match:
            scope, lang, seq = match.groups()
            entries[(scope or "", seq)][
                {"zh": "zh-Hant", "cn": "zh-Hans", "en": "en"}[lang]
            ] = path
    result = {}
    for group in entries.values():
        if len(group) > 1:
            for path in group.values():
                result[path] = group
    return result


def generic_description(path, title):
    if "/cn/" in path:
        return f"{title}：探索 Microsoft 365 Copilot 的实用案例与学习资源。"
    if "/en/" in path:
        return f"{title}: Explore practical Microsoft 365 Copilot examples and learning resources."
    return f"{title}：探索 Microsoft 365 Copilot 的實用範例與學習資源。"


def main():
    ET.register_namespace("", "http://www.sitemaps.org/schemas/sitemap/0.9")
    ET.register_namespace("xhtml", "http://www.w3.org/1999/xhtml")
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    xhtml = "{http://www.w3.org/1999/xhtml}"
    sitemap = ET.Element(ns + "urlset")
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "*.html"], cwd=ROOT
    ).decode("utf-8").strip("\0").split("\0")
    paths = [path for path in paths if not re.fullmatch(r"google[0-9a-f]{16}\.html", path, re.I)]
    groups = translations(paths)
    for path in sorted(paths):
        file = ROOT / path
        data = file.read_bytes()
        data = re.sub(
            re.escape(BEGIN) + b".*?" + re.escape(END) + b"\\r?\\n?",
            b"", data, flags=re.S,
        )
        match = re.search(rb"<title\b[^>]*>.*?</title\s*>", data, re.I | re.S)
        if not match:
            raise RuntimeError(f"Title missing: {path}")
        old_title = re.search(
            rb"<title\b[^>]*>(.*?)</title\s*>", match.group(), re.I | re.S
        ).group(1).decode("utf-8")
        title, description = PAGES.get(
            path, (html.unescape(old_title), generic_description(path, html.unescape(old_title)))
        )
        head = data[:data.lower().find(b"</head>")]
        if re.search(rb'<meta\s+[^>]*name=["\']description["\']', head, re.I):
            raise RuntimeError(f"Existing description requires review: {path}")
        if re.search(rb'<link\s+[^>]*rel=["\']canonical["\']', head, re.I):
            raise RuntimeError(f"Existing canonical requires review: {path}")
        alternates = "".join(
            f'<link rel="alternate" hreflang="{lang}" href="{url(target)}">\n'
            for lang, target in groups.get(path, {}).items()
        )
        metadata = (
            f"<title>{html.escape(title)}</title>\n"
            f"{BEGIN.decode()}\n"
            f'<meta name="description" content="{html.escape(description, quote=True)}">\n'
            f'<link rel="canonical" href="{url(path)}">\n'
            f"{alternates}"
            f"{END.decode()}\n"
        ).encode("utf-8")
        remainder = re.sub(rb"^\r?\n", b"", data[match.end():], count=1)
        new = data[:match.start()] + metadata + remainder
        if new != file.read_bytes():
            file.write_bytes(new)
        node = ET.SubElement(sitemap, ns + "url")
        ET.SubElement(node, ns + "loc").text = url(path)
        for lang, target in groups.get(path, {}).items():
            ET.SubElement(node, xhtml + "link", {
                "rel": "alternate", "hreflang": lang, "href": url(target)
            })
    ET.indent(sitemap, space="  ")
    ET.ElementTree(sitemap).write(
        ROOT / "sitemap.xml", encoding="utf-8", xml_declaration=True
    )
    print(f"Generated SEO metadata and sitemap for {len(paths)} pages.")


if __name__ == "__main__":
    main()
