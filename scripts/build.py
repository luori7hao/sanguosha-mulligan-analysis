#!/usr/bin/env python3
"""Build the static site from the research article and the shared math module.

Usage:
    python scripts/build.py
    python scripts/build.py --check
    python scripts/build.py --artifact

No dependency downloads, fabricated fallback data, or runtime article fetching.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = ROOT / "research" / "article.md"
TEMPLATE = ROOT / "scripts" / "page-template.html"
CSS = ROOT / "docs" / "assets" / "site.css"
SITE_JS = ROOT / "docs" / "assets" / "site.js"
MATH_JS = ROOT / "docs" / "assets" / "probability.js"
OUTPUT = ROOT / "docs" / "index.html"
PREVIEW = ROOT / ".work" / "preview.html"
MATHJAX_URL = "https://cdnjs.cloudflare.com/ajax/libs/mathjax/3.2.2/es5/tex-svg.min.js"

# Preserve original Markdown bytes and research/-relative source links.
# Rewrite only known anchor hrefs in rendered HTML, never article text.
SUPPORT_FILES = (
    ("research/article.md", "docs/article.md"),
    ("research/search-log.md", "docs/search-log.md"),
    ("research/sources.json", "docs/data/sources.json"),
    ("scripts/calculate.py", "docs/source/calculate.py"),
    ("scripts/verify_reference.py", "docs/source/verify_reference.py"),
)
ARTICLE_LOCAL_LINKS = {
    "article.md": "article.md",
    "../docs/assets/probability.js": "assets/probability.js",
    "../scripts/calculate.py": "source/calculate.py",
    "../scripts/verify_reference.py": "source/verify_reference.py",
    "../docs/data/results.json": "data/results.json",
    "sources.json": "data/sources.json",
    "search-log.md": "search-log.md",
}
# Exact project identity and paths only; third-party evidence stays untouched.
PROJECT_BLOB_PATH = re.compile(
    r"^/luori7hao/sanguosha-mulligan-analysis/blob/(?:main|v1\.[^/]+)/(.+)$"
)
PROJECT_BLOB_LINKS = {
    "research/article.md": "article.md",
    "docs/assets/probability.js": "assets/probability.js",
    "scripts/calculate.py": "source/calculate.py",
    "scripts/verify_reference.py": "source/verify_reference.py",
    "docs/data/results.json": "data/results.json",
    "research/sources.json": "data/sources.json",
    "research/search-log.md": "search-log.md",
}

# The page is a consumer of the agreed UMD contract, not a second math implementation.
NODE_COMPUTATION = r"""
'use strict';
const api = require(process.argv[1]);
if (!api || typeof api.successProbability !== 'function' || typeof api.farmerProbability !== 'function') {
  throw new Error('probability.js 必须导出 successProbability 和 farmerProbability。');
}
const common = {N:160, h:4, r:7, model:'return-first'};
const farmer = {...common, P:12, W:7};
const values = {
  AK_PERCENT: api.successProbability({...common, K:2, d:3, t:1, opponents:'none', o:0, b:0}),
  FARMER_PERCENT: api.farmerProbability({...farmer, event:'union'}),
  SAME_KIND_PERCENT: api.farmerProbability({...farmer, event:'same-kind'})
};
for (const [name, value] of Object.entries(values)) {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0 || value > 1) {
    throw new Error(`${name} 返回了无效概率。`);
  }
}
process.stdout.write(JSON.stringify(values));
"""


class BuildError(Exception):
    """A user-actionable missing input, tool, or build error."""


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise BuildError(f"无法读取 {path}：{error}") from error


def run(command: list[str], *, label: str, text: str | None = None, timeout: int = 30) -> str:
    try:
        result = subprocess.run(
            command, input=text, capture_output=True, text=True, encoding="utf-8",
            cwd=ROOT, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise BuildError(f"{label} 超过 {timeout} 秒，构建已停止，未生成替代数据。") from error
    except (OSError, UnicodeError) as error:
        raise BuildError(f"无法执行 {label}：{error}") from error
    if result.returncode:
        details = (result.stderr or result.stdout).strip()
        raise BuildError(f"{label} 失败（退出码 {result.returncode}）：\n{details}")
    return result.stdout


def require_inputs() -> None:
    inputs = (ARTICLE, TEMPLATE, CSS, SITE_JS, MATH_JS) + tuple(
        ROOT / source for source, _ in SUPPORT_FILES
    )
    missing = [path for path in inputs if not path.is_file()]
    if missing:
        paths = "\n".join(f"  {path}" for path in missing)
        raise BuildError(f"构建输入尚未完成：\n{paths}\n请等待对应上游文件完成；不会填入假文章或假概率。")


def tools() -> tuple[str, str]:
    pandoc = shutil.which("pandoc")
    node = shutil.which("node")
    if not pandoc:
        raise BuildError("未找到系统 pandoc。请安装 Pandoc 并加入 PATH（https://pandoc.org/installing.html），然后重试。")
    if not node:
        raise BuildError("未找到系统 node。请安装 Node.js 并加入 PATH，以执行共享概率模块；不需要 npm install。")
    return pandoc, node


# Passive Pandoc HTML only: no arbitrary attributes, CSS or executable schemes.
ARTICLE_TAGS = frozenset({
    "a", "abbr", "b", "blockquote", "br", "caption", "code", "col", "colgroup",
    "dd", "del", "div", "dl", "dt", "em", "figcaption", "figure", "h1", "h2",
    "h3", "h4", "h5", "h6", "hr", "i", "img", "li", "ol", "p", "pre", "s",
    "section", "small", "span", "strong", "sub", "sup", "table", "tbody", "td",
    "tfoot", "th", "thead", "tr", "ul", "wbr",
})
ARTICLE_ATTRIBUTES = frozenset({
    "id", "class", "title", "lang", "dir", "role", "aria-label",
    "aria-labelledby", "aria-describedby", "aria-hidden",
})
ARTICLE_TAG_ATTRIBUTES = {
    "a": frozenset({"href", "rel"}),
    "img": frozenset({"src", "alt", "width", "height"}),
    "ol": frozenset({"start", "type"}),
    "li": frozenset({"value"}),
    "col": frozenset({"span"}),
    "colgroup": frozenset({"span"}),
    "td": frozenset({"colspan", "rowspan", "headers"}),
    "th": frozenset({"colspan", "rowspan", "headers", "scope"}),
}
HTML_VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "param", "source", "track", "wbr",
})


def safe_article_url(value: str) -> bool:
    # Reject controls before urlsplit can strip them (browsers also ignore tabs
    # and newlines inside schemes). HTMLParser has already decoded entities.
    if any(ord(char) < 32 or ord(char) == 127 for char in value) or "\\" in value:
        return False
    value = value.strip()
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    if parsed.scheme:
        return parsed.scheme.lower() in {"http", "https"} and bool(parsed.netloc)
    # Local paths, query strings and fragment/footnote links remain usable.
    return not parsed.netloc and not value.startswith("//") and ":" not in parsed.path.split("/", 1)[0]


def local_article_href(value: str) -> str:
    """Map known self-references, preserving query/fragment and other URLs."""
    parsed = urlsplit(value.strip())
    mapped = None
    if not parsed.scheme and not parsed.netloc:
        mapped = ARTICLE_LOCAL_LINKS.get(parsed.path)
    elif parsed.scheme.lower() in {"http", "https"} and parsed.netloc == "github.com":
        match = PROJECT_BLOB_PATH.fullmatch(parsed.path)
        if match:
            mapped = PROJECT_BLOB_LINKS.get(match.group(1))
    if mapped is None:
        return value
    return mapped + ("?" + parsed.query if parsed.query else "") + ("#" + parsed.fragment if parsed.fragment else "")


class ArticleSanitizer(HTMLParser):
    """Serialize a balanced, allowlisted fragment; discard forbidden subtrees."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[tuple[str, bool]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        allowed = tag in ARTICLE_TAGS and (not self.stack or self.stack[-1][1])
        if allowed:
            kept = []
            seen = set()
            for name, value in attrs:
                if name in seen or value is None:
                    continue
                seen.add(name)
                if name not in ARTICLE_ATTRIBUTES and name not in ARTICLE_TAG_ATTRIBUTES.get(tag, ()):
                    continue
                if name in {"href", "src"} and not safe_article_url(value):
                    continue
                if tag == "a" and name == "href":
                    value = local_article_href(value)
                kept.append(f' {name}="{escape(value, quote=True)}"')
            self.parts.append(f"<{tag}{''.join(kept)}>")
        if tag not in HTML_VOID_TAGS:
            self.stack.append((tag, allowed))

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                for name, allowed in reversed(self.stack[index:]):
                    if allowed:
                        self.parts.append(f"</{name}>")
                del self.stack[index:]
                break

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in HTML_VOID_TAGS:
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if not self.stack or self.stack[-1][1]:
            self.parts.append(escape(data, quote=False))

    def fragment(self) -> str:
        return "".join(self.parts) + "".join(f"</{tag}>" for tag, allowed in reversed(self.stack) if allowed)


def sanitize_article_html(html: str) -> str:
    parser = ArticleSanitizer()
    parser.feed(html)
    parser.close()
    return parser.fragment()


def article_html(pandoc: str) -> str:
    source = read_text(ARTICLE)
    if not source.strip():
        raise BuildError(f"研究文章为空：{ARTICLE}。请等待上游正文，不生成占位文章。")
    # Disabling raw HTML alone does not filter Pandoc link/image attributes.
    # Sanitize the generated HTML too. The research TeX is reviewed, trusted
    # text; this HTML allowlist is NOT a third-party TeX sandbox.
    rendered = run([
        pandoc, "--from=markdown+footnotes+tex_math_dollars+tex_math_single_backslash+ascii_identifiers-raw_html",
        "--to=html5", "--wrap=none", "--shift-heading-level-by=1",
        "--id-prefix=research-", "--metadata=lang:zh-CN", f"--mathjax={MATHJAX_URL}",
    ], label="Pandoc 文章渲染", text=source)
    return sanitize_article_html(rendered).strip()


def headline_values(node: str) -> dict[str, str]:
    raw = run([node, "-e", NODE_COMPUTATION, str(MATH_JS)], label="Node 概率计算", timeout=20)
    try:
        values = json.loads(raw)
    except json.JSONDecodeError as error:
        raise BuildError("概率模块没有返回可解析的 JSON；模块加载时不能向 stdout 打印额外日志。") from error
    expected = {"AK_PERCENT", "FARMER_PERCENT", "SAME_KIND_PERCENT"}
    if not isinstance(values, dict) or set(values) != expected:
        raise BuildError("概率模块返回值缺少首页所需的三个事件。")
    output = {}
    for key, value in values.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
            raise BuildError(f"{key} 不是 [0,1] 内的有限概率。")
        output[key] = f"{value * 100:.2f}"
    return output


def build_html(pandoc: str, node: str) -> str:
    template = read_text(TEMPLATE)
    values = headline_values(node)
    values["ARTICLE"] = article_html(pandoc)
    placeholders = re.findall(r"\{\{([A-Z_]+)\}\}", template)
    if set(placeholders) != set(values) or any(placeholders.count(key) != 1 for key in values):
        raise BuildError("页面模板必须各含一个 ARTICLE、AK_PERCENT、FARMER_PERCENT、SAME_KIND_PERCENT 占位符。")
    # One pass: text resembling a template token inside the article stays literal.
    html = re.sub(r"\{\{([A-Z_]+)\}\}", lambda match: values[match.group(1)], template)
    return html.rstrip() + "\n"


def escaped_script(source: str) -> str:
    # The HTML parser terminates a script even inside a JavaScript string/comment.
    return re.sub(r"</script", r"<\/script", source, flags=re.IGNORECASE)


def artifact_fragment(html: str) -> str:
    css = read_text(CSS)
    if re.search(r"</style", css, flags=re.IGNORECASE):
        raise BuildError("CSS 含有会截断内联 style 的文本，无法安全生成预览片段。")
    local_css = '<link rel="stylesheet" href="assets/site.css">'
    math_tag = '<script id="probability-module" defer src="assets/probability.js"></script>'
    js_tag = '<script defer src="assets/site.js"></script>'
    if any(html.count(tag) != 1 for tag in (local_css, math_tag, js_tag)):
        raise BuildError("模板的本地 CSS/JS 引用与预览内联约定不一致。")
    # Place local executable scripts after the fragment's content so they also
    # work when the host inserts the fragment into an already-loaded document.
    fragment = html.replace(local_css, f"<style>\n{css.rstrip()}\n</style>")
    fragment = fragment.replace(math_tag, "").replace(js_tag, "")
    fragment = re.sub(r"<!doctype\s+html\s*>", "", fragment, flags=re.IGNORECASE)
    fragment = re.sub(r"</?(?:html|head|body)\b[^>]*>", "", fragment, flags=re.IGNORECASE)
    scripts = (
        '<script id="probability-module">\n' + escaped_script(read_text(MATH_JS)) + '\n</script>\n'
        '<script>\n' + escaped_script(read_text(SITE_JS)) + '\n</script>\n'
    )
    fragment = fragment.strip() + "\n" + scripts
    if len(fragment.encode("utf-8")) > 16 * 1024 * 1024:
        raise BuildError("预览片段超过 16 MB，不能生成 Artifact。")
    return fragment


def compare(path: Path, expected: str) -> bool:
    if not path.is_file():
        print(f"缺少生成文件：{path}", file=sys.stderr)
        return False
    if read_text(path) != expected:
        print(f"生成文件已过期：{path}", file=sys.stderr)
        return False
    print(f"同步：{path}")
    return True


def write_output(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Explicit LF makes --check stable across Windows and Linux.
    try:
        with path.open("w", encoding="utf-8", newline="\n") as file:
            file.write(content)
    except OSError as error:
        raise BuildError(f"无法写入 {path}：{error}") from error
    print(f"生成：{path}")


def support_contents() -> list[tuple[Path, bytes]]:
    """Read trusted, existing local inputs only; never fetch linked sources."""
    contents = []
    for source, destination in SUPPORT_FILES:
        try:
            contents.append((ROOT / destination, (ROOT / source).read_bytes()))
        except OSError as error:
            raise BuildError(f"无法读取支持文件 {ROOT / source}：{error}") from error
    return contents


def compare_support(path: Path, expected: bytes) -> bool:
    if not path.is_file():
        print(f"缺少生成文件：{path}", file=sys.stderr)
        return False
    try:
        matches = path.read_bytes() == expected
    except OSError as error:
        raise BuildError(f"无法读取支持文件 {path}：{error}") from error
    if not matches:
        print(f"生成文件已过期：{path}", file=sys.stderr)
        return False
    print(f"同步：{path}")
    return True


def write_support(path: Path, content: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    except OSError as error:
        raise BuildError(f"无法写入支持文件 {path}：{error}") from error
    print(f"复制：{path}")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="从研究 Markdown 和概率模块构建静态页面，不下载构建依赖。")
    parser.add_argument("--check", action="store_true", help="仅比较应生成内容；现有文件缺失或过期时返回非零")
    parser.add_argument("--artifact", action="store_true", help="同时生成 .work/preview.html 内联预览片段；不会发布")
    args = parser.parse_args(argv)
    try:
        require_inputs()
        pandoc, node = tools()
        html = build_html(pandoc, node)
        outputs = [(OUTPUT, html)]
        supporting = support_contents()
        if args.artifact:
            outputs.append((PREVIEW, artifact_fragment(html)))
        if args.check:
            results = [compare(path, content) for path, content in outputs]
            results.extend(compare_support(path, content) for path, content in supporting)
            if not all(results):
                print("请运行 python scripts/build.py" + (" --artifact" if args.artifact else "") + " 更新生成文件。", file=sys.stderr)
                return 1
        else:
            for path, content in outputs:
                write_output(path, content)
            for path, content in supporting:
                write_support(path, content)
    except BuildError as error:
        print(f"构建停止：{error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
