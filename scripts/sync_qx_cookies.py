#!/usr/bin/env python3
"""Aggregate external Quantumult X and Loon Cookie rules."""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from urllib.error import URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
SOURCES_FILE = ROOT / "quantumultx" / "sources.json"
SNIPPET_FILE = ROOT / "quantumultx" / "cookies.snippet"
README_FILE = ROOT / "quantumultx" / "README.md"
SUPPORTED_TYPES = {"loon_lpx", "qx_snippet", "script_comment"}
SCRIPT_RULE = re.compile(
    r"^(?P<regex>.+?)\s+url\s+"
    r"(?P<kind>script-(?:request|response)-(?:header|body))\s+"
    r"(?P<script>https?://\S+)\s*$"
)
LOON_RULE_START = re.compile(
    r"^(?P<action>request|response)\s+if\s+\$\{url\}\s*~=\s*/", re.IGNORECASE
)
LOON_SCRIPT = re.compile(r"\bthen\s+script\(\"(?P<script>[^\"]+)\"\)", re.IGNORECASE)
LOON_CLASSIC_RULE = re.compile(
    r"^(?P<action>http-request|http-response)\s+(?P<regex>\S+)\s+(?P<params>.+?)\s*$",
    re.IGNORECASE,
)
VALID_PLATFORMS = {"App", "小程序", "未注明"}


@dataclass(frozen=True)
class Rule:
    regex: str
    kind: str
    script_url: str
    tag: str


@dataclass(frozen=True)
class ParsedSource:
    hostnames: tuple[str, ...]
    rules: tuple[Rule, ...]


def rule_platform(rule: Rule, default_platform: str | None = None) -> str:
    script_path = urlsplit(rule.script_url).path.lower()
    if "/miniprogram/" in script_path:
        return "小程序"
    if "/app/" in script_path:
        return "App"
    return default_platform or "未注明"


def _hostnames_from_lines(lines: list[str]) -> list[str]:
    hostnames: list[str] = []
    for line in lines:
        match = re.match(r"^\s*hostname\s*=\s*(.*?)\s*$", line, re.IGNORECASE)
        if match:
            values = match.group(1).split("#", 1)[0]
            hostnames.extend(host.strip() for host in values.split(",") if host.strip())
    return hostnames


def _rule_from_qx_line(line: str, tag: str) -> Rule | None:
    match = SCRIPT_RULE.match(line.strip())
    if not match:
        return None
    return Rule(
        regex=match.group("regex").strip(),
        kind=match.group("kind"),
        script_url=match.group("script"),
        tag=tag or Path(match.group("script").split("?", 1)[0]).stem,
    )


def _loon_url_regex(line: str, start: int) -> str | None:
    escaped = False
    for index in range(start, len(line)):
        char = line[index]
        if char == "\\" and not escaped:
            escaped = True
            continue
        if char == "/" and not escaped:
            closing = re.match(r"[a-z]*\s*(?:&&|\bthen\b)", line[index + 1 :], re.IGNORECASE)
            if closing:
                return line[start:index]
        escaped = False
    return None


def parse_loon_lpx(text: str) -> ParsedSource:
    section = ""
    script_lines: list[str] = []
    mitm_lines: list[str] = []
    rules: list[Rule] = []

    for line in text.splitlines():
        section_match = re.match(r"^\s*\[([^\]]+)\]\s*$", line)
        if section_match:
            section = section_match.group(1).strip().lower()
            continue
        if section == "mitm":
            mitm_lines.append(line)
        elif section == "script":
            script_lines.append(line)

    for line in script_lines:
        line = line.strip()
        start_match = LOON_RULE_START.match(line)
        if not start_match:
            if re.match(r"^(?:request|response)\s+if\s+\$\{url\}", line, re.IGNORECASE):
                raise ValueError(f"Unable to parse Loon URL rule: {line}")
            continue
        url_regex = _loon_url_regex(line, start_match.end())
        script_match = LOON_SCRIPT.search(line)
        if url_regex is None or script_match is None:
            raise ValueError(f"Unable to parse Loon URL rule: {line}")
        tag_match = re.search(r'\btag\s*=\s*"([^"]+)"', line)
        if not tag_match:
            raise ValueError(f"Loon rule has no tag: {line.strip()}")
        requires_body = bool(
            re.search(r"\brequires_body\s*=\s*true\b", line, re.IGNORECASE)
        )
        action = start_match.group("action").lower()
        kind = f"script-{action}-{'body' if requires_body else 'header'}"
        rules.append(
            Rule(
                regex=url_regex,
                kind=kind,
                script_url=script_match.group("script"),
                tag=tag_match.group(1),
            )
        )

    return ParsedSource(tuple(_hostnames_from_lines(mitm_lines)), tuple(rules))


def parse_qx_snippet(text: str) -> ParsedSource:
    lines = text.splitlines()
    rules: list[Rule] = []
    for index, line in enumerate(lines):
        if line.lstrip().startswith("#"):
            continue
        previous = index - 1
        while previous >= 0 and not lines[previous].strip():
            previous -= 1
        tag = ""
        if previous >= 0 and lines[previous].lstrip().startswith("#"):
            tag = lines[previous].lstrip()[1:].strip()
            if tag.startswith("[同 URL 冲突"):
                tag = ""
        rule = _rule_from_qx_line(line, tag)
        if rule:
            rules.append(rule)
    return ParsedSource(tuple(_hostnames_from_lines(lines)), tuple(rules))


def _script_header_lines(text: str) -> list[str]:
    """Return comment contents before the first script-code line."""
    result: list[str] = []
    in_block = False
    for line in text.splitlines():
        stripped = line.strip()
        if in_block:
            end = stripped.find("*/")
            content = stripped if end < 0 else stripped[:end]
            content = re.sub(r"^\*\s?", "", content)
            result.append(content)
            if end >= 0:
                in_block = False
                if stripped[end + 2 :].strip():
                    break
            continue
        if not stripped:
            continue
        if stripped.startswith("/*"):
            content = stripped[2:]
            end = content.find("*/")
            if end >= 0:
                result.append(content[:end])
                if content[end + 2 :].strip():
                    break
            else:
                in_block = True
                result.append(content)
            continue
        if stripped.startswith("//") or stripped.startswith("#"):
            result.append(re.sub(r"^(?://|#)\s?", "", stripped))
            continue
        break
    return result


def _rule_from_loon_classic_line(line: str, fallback_tag: str) -> Rule | None:
    match = LOON_CLASSIC_RULE.match(line.strip())
    if not match:
        return None
    params = match.group("params")
    script_match = re.search(r"\bscript-path\s*=\s*(?P<script>https?://[^,\s]+)", params, re.IGNORECASE)
    if not script_match:
        return None
    requires_body = bool(
        re.search(r"\brequires-body\s*=\s*(?:true|1)\b", params, re.IGNORECASE)
    )
    tag_match = re.search(r'\btag\s*=\s*(?:"(?P<qtag>[^"]+)"|(?P<tag>[^,]+))', params, re.IGNORECASE)
    tag = ""
    if tag_match:
        tag = (tag_match.group("qtag") or tag_match.group("tag") or "").strip()
    action = match.group("action").lower().split("-", 1)[1]
    script_url = script_match.group("script").strip()
    return Rule(
        regex=match.group("regex").strip(),
        kind=f"script-{action}-{'body' if requires_body else 'header'}",
        script_url=script_url,
        tag=tag or fallback_tag or Path(script_url.split("?", 1)[0]).stem,
    )


def parse_loon_classic(text: str) -> ParsedSource:
    lines = text.splitlines()
    rules: list[Rule] = []
    for index, line in enumerate(lines):
        if line.lstrip().startswith("#"):
            continue
        previous = index - 1
        while previous >= 0 and not lines[previous].strip():
            previous -= 1
        fallback_tag = ""
        if previous >= 0 and lines[previous].lstrip().startswith("#"):
            fallback_tag = lines[previous].lstrip()[1:].strip()
        rule = _rule_from_loon_classic_line(line, fallback_tag)
        if rule:
            rules.append(rule)
    return ParsedSource(tuple(_hostnames_from_lines(lines)), tuple(rules))


def parse_script_comment(text: str) -> ParsedSource:
    header_text = "\n".join(_script_header_lines(text))
    parsed = parse_qx_snippet(header_text)
    if parsed.rules:
        return parsed
    return parse_loon_classic(header_text)


def parse_source(source_type: str, text: str) -> ParsedSource:
    if source_type == "loon_lpx":
        return parse_loon_lpx(text)
    if source_type == "qx_snippet":
        return parse_qx_snippet(text)
    if source_type == "script_comment":
        return parse_script_comment(text)
    raise ValueError(f"Unsupported source type: {source_type}")


def load_sources(path: Path = SOURCES_FILE) -> list[dict[str, object]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Unable to read {path}: {error}") from error
    if not isinstance(data, list):
        raise ValueError("sources.json must contain a JSON array")

    for index, source in enumerate(data):
        if not isinstance(source, dict):
            raise ValueError(f"Source #{index + 1} must be an object")
        for field in ("name", "enabled", "type", "url"):
            if field not in source:
                raise ValueError(f"Source #{index + 1} is missing {field!r}")
        if not isinstance(source["name"], str) or not source["name"].strip():
            raise ValueError(f"Source #{index + 1} has an invalid name")
        if not isinstance(source["enabled"], bool):
            raise ValueError(f"Source {source['name']!r} has a non-boolean enabled value")
        if not isinstance(source["type"], str) or source["type"] not in SUPPORTED_TYPES:
            raise ValueError(f"Source {source['name']!r} has unsupported type {source['type']!r}")
        if not isinstance(source["url"], str) or not source["url"].startswith(("http://", "https://")):
            raise ValueError(f"Source {source['name']!r} has an invalid URL")
        for field in ("include_tags", "exclude_tags"):
            value = source.get(field, [])
            if not isinstance(value, list) or not all(isinstance(tag, str) for tag in value):
                raise ValueError(f"Source {source['name']!r} has an invalid {field}")
            source[field] = value
        if "platform" in source:
            platform = source["platform"]
            if not isinstance(platform, str) or platform not in VALID_PLATFORMS:
                raise ValueError(f"Source {source['name']!r} has an invalid platform {platform!r}")
    return data


def fetch_source(url: str) -> str:
    request = Request(url, headers={"User-Agent": "Proxy-qx-cookie-sync/1.0"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8-sig")


def filter_rules(source: dict[str, object], rules: tuple[Rule, ...]) -> list[Rule]:
    include_tags = set(source["include_tags"])
    exclude_tags = set(source["exclude_tags"])
    return [
        rule
        for rule in rules
        if (not include_tags or rule.tag in include_tags) and rule.tag not in exclude_tags
    ]


def deduplicate_rules(rules_by_source: list[list[Rule]]) -> list[list[Rule]]:
    seen_regexes: set[str] = set()
    deduplicated: list[list[Rule]] = []
    for rules in rules_by_source:
        unique_rules: list[Rule] = []
        for rule in rules:
            if rule.regex in seen_regexes:
                continue
            seen_regexes.add(rule.regex)
            unique_rules.append(rule)
        deduplicated.append(unique_rules)
    return deduplicated


def merge_hostnames(hostnames: list[str]) -> list[str]:
    unique: list[str] = []
    seen: set[str] = set()
    wildcard_suffixes: set[str] = set()
    for hostname in hostnames:
        key = hostname.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(hostname)
        if key.startswith("*."):
            wildcard_suffixes.add(key[2:])
    return [
        hostname
        for hostname in unique
        if not any(
            not hostname.lower().startswith("*.")
            and hostname.lower().endswith("." + suffix)
            for suffix in wildcard_suffixes
        )
    ]


def _source_repo_link(name: str, source_url: str) -> str:
    if re.fullmatch(r"[\w.-]+/[\w.-]+", name):
        url = f"https://github.com/{name}"
    else:
        url = source_url
    return f"[{name}]({url})"


def render_readme(readme: str, sources: list[dict[str, object]], rules_by_source: list[list[Rule]]) -> str:
    rows: list[str] = []
    services: dict[tuple[str, str], tuple[dict[str, object], set[str]]] = {}
    platform_order = {"App": 0, "小程序": 1, "未注明": 2}
    for source, rules in zip(sources, rules_by_source):
        default_platform = source.get("platform")
        default_platform = default_platform if isinstance(default_platform, str) else None
        for rule in rules:
            key = (rule.tag, str(source["name"]))
            if key not in services:
                services[key] = (source, set())
            services[key][1].add(rule_platform(rule, default_platform))

    index = 0
    for (tag, source_name), (source, platforms) in services.items():
        index += 1
        service = re.sub(r"\s+Cookie$", "", tag, flags=re.IGNORECASE)
        platform = " / ".join(sorted(platforms, key=platform_order.__getitem__))
        repo = _source_repo_link(source_name, str(source["url"]))
        rows.append(f"| {index} | {service} | {platform} | {repo} |")

    support_table = "\n".join(
        [
            "## 支持的 Cookie 规则",
            "",
            "| 序号 | 支持的 Cookie 服务 | 类型 | 脚本来源仓库 |",
            "| ---: | --- | --- | --- |",
            *(rows or ["| - | 暂无已启用规则 | - |"]),
        ]
    ) + "\n"
    updated, count = re.subn(
        r"## 支持的 Cookie 规则\s*\n.*?(?=\n## |\Z)",
        support_table,
        readme,
        count=1,
        flags=re.DOTALL,
    )
    if count != 1:
        raise ValueError("README.md is missing the '支持的 Cookie 规则' section")

    files_section = re.search(r"## 文件\s*\n(.*?)(?=\n## |\Z)", updated, re.DOTALL)
    if not files_section:
        raise ValueError("README.md is missing the '文件' section")
    file_table = files_section.group(1)
    if "`sources.json`" not in file_table:
        file_table = file_table.rstrip() + "\n| `sources.json` | 外部 Cookie 规则来源配置 |"
        updated = (
            updated[: files_section.start(1)]
            + file_table
            + updated[files_section.end(1) :]
        )
    return updated.rstrip() + "\n"


def render_snippet(
    sources: list[dict[str, object]],
    parsed_sources: list[ParsedSource],
    rules_by_source: list[list[Rule]],
) -> str:
    hostnames = merge_hostnames(
        [hostname for parsed in parsed_sources for hostname in parsed.hostnames]
    )
    lines = ["#!name=获取 Cookies", f"hostname = {', '.join(hostnames)}", ""]
    for source, rules in zip(sources, rules_by_source):
        if not rules:
            continue
        if lines[-1] != "":
            lines.append("")
        default_platform = source.get("platform")
        default_platform = default_platform if isinstance(default_platform, str) else None
        lines.append(f"# 来源：{source['name']}")
        for rule in rules:
            lines.append("")
            lines.extend(
                [
                    f"# [{rule_platform(rule, default_platform)}] {rule.tag}",
                    f"{rule.regex} url {rule.kind} {rule.script_url}",
                ]
            )
    return "\n".join(lines).rstrip() + "\n"


def write_if_changed(path: Path, content: str) -> None:
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return
    with path.open("w", encoding="utf-8", newline="\n") as output:
        output.write(content)


def synchronize() -> None:
    sources = load_sources()
    parsed_sources: list[ParsedSource] = []
    rules_by_source: list[list[Rule]] = []
    active_sources: list[dict[str, object]] = []
    for source in sources:
        if not source["enabled"]:
            continue
        try:
            text = fetch_source(str(source["url"]))
        except (URLError, TimeoutError, OSError) as error:
            raise RuntimeError(
                f"Unable to fetch source {source['name']!r} ({source['url']}): {error}"
            ) from error
        parsed = parse_source(str(source["type"]), text)
        active_sources.append(source)
        parsed_sources.append(parsed)
        rules_by_source.append(filter_rules(source, parsed.rules))

    rules_by_source = deduplicate_rules(rules_by_source)
    snippet = render_snippet(active_sources, parsed_sources, rules_by_source)
    readme = render_readme(README_FILE.read_text(encoding="utf-8"), active_sources, rules_by_source)
    write_if_changed(SNIPPET_FILE, snippet)
    write_if_changed(README_FILE, readme)


def main() -> int:
    try:
        synchronize()
    except (OSError, ValueError, RuntimeError) as error:
        print(f"sync_qx_cookies.py: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
