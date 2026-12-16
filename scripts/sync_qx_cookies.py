#!/usr/bin/env python3
"""Aggregate external Quantumult X / Loon Cookie rules and QingLong task manifest."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
SOURCES_FILE = ROOT / "quantumultx" / "sources.json"
SNIPPET_FILE = ROOT / "quantumultx" / "cookies.snippet"
README_FILE = ROOT / "quantumultx" / "README.md"
MANIFEST_FILE = ROOT / "quantumultx" / "qinglong-manifest.json"
BOXJS_FILE = ROOT / "quantumultx" / "boxjs.json"
DEFAULT_REPO_RAW_BASE = "https://raw.githubusercontent.com/beenewtree/Proxy/main"
BOXJS_DEFAULT_ICONS = [
    "https://raw.githubusercontent.com/Orz-3/mini/master/Alpha/box.png",
    "https://raw.githubusercontent.com/Orz-3/mini/master/Color/box.png",
]
SUPPORTED_TYPES = {"loon_lpx", "qx_snippet", "script_comment"}
VALID_PLATFORMS = {"App", "小程序", "未注明"}
VALID_SOURCE_MODES = {"boxjs_authoritative", "boxjs_if_present_else_ql_env"}

SCRIPT_RULE = re.compile(
    r"^(?P<regex>.+?)\s+url\s+"
    r"(?P<kind>script-(?:request|response)-(?:header|body))\s+"
    r"(?P<script>https?://\S+)\s*$"
)
LOON_RULE_START = re.compile(
    r"^(?P<action>request|response)\s+if\s+\$\{url\}\s*~=\s*/", re.IGNORECASE
)
LOON_SCRIPT = re.compile(r'\bthen\s+script\("(?P<script>[^"]+)"\)', re.IGNORECASE)
LOON_CLASSIC_RULE = re.compile(
    r"^(?P<action>http-request|http-response)\s+(?P<regex>\S+)\s+(?P<params>.+?)\s*$",
    re.IGNORECASE,
)
QX_TASK_RULE = re.compile(
    r"^(?P<cron>\S+\s+\S+\s+\S+\s+\S+\s+\S+)\s+(?P<script>https?://[^,\s]+)(?P<rest>.*)$"
)
LOON_CRON_RULE = re.compile(
    r'^cron\s+"(?P<cron>\S+\s+\S+\s+\S+\s+\S+\s+\S+)"\s+(?P<params>.+?)\s*$',
    re.IGNORECASE,
)
CRON_FIVE_FIELD = re.compile(r"^\S+\s+\S+\s+\S+\s+\S+\s+\S+$")
NODE_BRANCH_RE = re.compile(
    r"isNode\(\)|typeof\s+module\s*!==|require\(['\"](?:https?|axios|got|node-fetch)"
)
COOKIE_ONLY_SUFFIXES = (".cookie.js", ".inject.js", ".data.js")

IGNORE_EXACT_KEYS = {
    "is_debug",
    "is_dedug",
    "debug",
    "bark_key",
    "mc_debug",
    "node_env",
    "path",
    "home",
    "pwd",
    "fskey",
    "tz",
    "lang",
    "term",
}
IGNORE_KEY_PREFIXES = (
    "@chavy_",
    "cfg_",
    "ql_",
    "bark_",
    "push_",
    "tg_",
    "dd_",
    "qywx_",
    "gotify_",
    "igot_",
    "pushplus_",
    "deer_",
    "server_",
    "httpapi",
    "notify_",
)
IGNORE_KEY_SUFFIXES = (
    "_code",
    "_clear",
    "_debug",
    "_dedug",
    "_status",
    "_state",
    "_run_state",
    "_track",
    "_done",
    "_target",
    "_pending",
    "_sms_pending",
    "_delete_cookie",
    "_random",
    "_window",
    "_lottery",
    "_request_time",
    "_req_interval",
    "_msg_max_num",
)
AUX_KEY_SUFFIXES = (
    "_ua",
    "_replay",
    "_games",
    "_game_roles",
    "_remove",
    "_water",
    "_switch",
    "_notify",
    "_enable",
    "_mute",
    "_silent",
)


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


def is_http_url(value: str) -> bool:
    return value.startswith(("http://", "https://"))


def resolve_local_path(rel_path: str, root: Path = ROOT) -> Path:
    candidate = (root / rel_path).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as error:
        raise ValueError(f"Local path escapes repository root: {rel_path!r}") from error
    return candidate


def resolve_public_url(url_or_path: str, raw_base: str = DEFAULT_REPO_RAW_BASE) -> str:
    if is_http_url(url_or_path):
        return url_or_path
    normalized = url_or_path.lstrip("./").replace("\\", "/")
    return f"{raw_base.rstrip('/')}/{normalized}"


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


def _validate_cron_field(source_name: str, value: object) -> list[dict[str, str]]:
    if isinstance(value, str):
        sched = value.strip()
        if not CRON_FIVE_FIELD.match(sched):
            raise ValueError(f"Source {source_name!r} has an invalid cron expression {value!r}")
        return [{"schedule": sched, "name": ""}]
    if isinstance(value, list):
        items: list[dict[str, str]] = []
        for entry in value:
            if isinstance(entry, str):
                sched = entry.strip()
                if not CRON_FIVE_FIELD.match(sched):
                    raise ValueError(
                        f"Source {source_name!r} has an invalid cron expression {entry!r}"
                    )
                items.append({"schedule": sched, "name": ""})
            elif isinstance(entry, dict):
                sched = str(entry.get("schedule") or "").strip()
                name = str(entry.get("name") or "").strip()
                if not CRON_FIVE_FIELD.match(sched):
                    raise ValueError(
                        f"Source {source_name!r} has an invalid cron schedule {sched!r}"
                    )
                items.append({"schedule": sched, "name": name})
            else:
                raise ValueError(f"Source {source_name!r} has an invalid cron entry {entry!r}")
        if not items:
            raise ValueError(f"Source {source_name!r} has an empty cron list")
        return items
    raise ValueError(f"Source {source_name!r} has an invalid cron value {value!r}")


def load_sources(path: Path = SOURCES_FILE, root: Path = ROOT) -> list[dict[str, object]]:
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
        source_name = str(source["name"])
        if not isinstance(source["enabled"], bool):
            raise ValueError(f"Source {source_name!r} has a non-boolean enabled value")
        if not isinstance(source["type"], str) or source["type"] not in SUPPORTED_TYPES:
            raise ValueError(f"Source {source_name!r} has unsupported type {source['type']!r}")
        if not isinstance(source["url"], str) or not source["url"].strip():
            raise ValueError(f"Source {source_name!r} has an invalid URL")
        if not is_http_url(source["url"]):
            resolve_local_path(source["url"], root=root)
        for field in ("include_tags", "exclude_tags"):
            value = source.get(field, [])
            if not isinstance(value, list) or not all(isinstance(tag, str) for tag in value):
                raise ValueError(f"Source {source_name!r} has an invalid {field}")
            source[field] = value
        if "platform" in source:
            platform = source["platform"]
            if not isinstance(platform, str) or platform not in VALID_PLATFORMS:
                raise ValueError(f"Source {source_name!r} has an invalid platform {platform!r}")
        if "qinglong" in source and not isinstance(source["qinglong"], bool):
            raise ValueError(f"Source {source_name!r} has a non-boolean qinglong value")
        if "run_url" in source:
            run_url = source["run_url"]
            if not isinstance(run_url, str) or not run_url.strip():
                raise ValueError(f"Source {source_name!r} has an invalid run_url")
            if not is_http_url(run_url):
                resolve_local_path(run_url, root=root)
        if "boxjs_url" in source:
            boxjs_url = source["boxjs_url"]
            if not isinstance(boxjs_url, str) or not boxjs_url.strip():
                raise ValueError(f"Source {source_name!r} has an invalid boxjs_url")
            if not is_http_url(boxjs_url):
                resolve_local_path(boxjs_url, root=root)
        if "icon" in source:
            icon = source["icon"]
            if not isinstance(icon, str) or not icon.strip():
                raise ValueError(f"Source {source_name!r} has an invalid icon")
            if not is_http_url(icon):
                resolve_local_path(icon, root=root)
        if "icons" in source:
            icons = source["icons"]
            if (
                not isinstance(icons, list)
                or not (1 <= len(icons) <= 2)
                or not all(isinstance(item, str) and item.strip() for item in icons)
            ):
                raise ValueError(f"Source {source_name!r} has an invalid icons list")
            for item in icons:
                if not is_http_url(item):
                    resolve_local_path(item, root=root)
        for field in ("app_id", "task_name"):
            if field in source:
                val = source[field]
                if not isinstance(val, str) or not val.strip():
                    raise ValueError(f"Source {source_name!r} has an invalid {field}")
        for field in ("cookie_keys", "aux_keys"):
            if field in source:
                val = source[field]
                if not isinstance(val, list) or not all(isinstance(k, str) and k.strip() for k in val):
                    raise ValueError(f"Source {source_name!r} has an invalid {field}")
        if "cron" in source:
            _validate_cron_field(source_name, source["cron"])
        if "source_mode" in source:
            mode = source["source_mode"]
            if not isinstance(mode, str) or mode not in VALID_SOURCE_MODES:
                raise ValueError(f"Source {source_name!r} has an invalid source_mode {mode!r}")
    return data


def fetch_source(url_or_path: str, root: Path = ROOT) -> str:
    if not is_http_url(url_or_path):
        local_file = resolve_local_path(url_or_path, root=root)
        return local_file.read_text(encoding="utf-8-sig")
    request = Request(url_or_path, headers={"User-Agent": "Proxy-qx-cookie-sync/1.0"})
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


# ---------- QingLong Manifest Metadata Extraction ----------

def strip_env_boilerplate(script_text: str) -> str:
    """Exclude Chavy's standard trailing `function Env(...)` helper from static scans."""
    match = re.search(r"^\s*function\s+Env\s*\(", script_text, re.MULTILINE)
    if match:
        return script_text[: match.start()]
    return script_text


def _is_ignored_key(key: str) -> bool:
    kl = key.lower()
    if not key or len(key) > 80 or any(ch.isspace() for ch in key):
        return True
    if kl in IGNORE_EXACT_KEYS:
        return True
    if kl.startswith(IGNORE_KEY_PREFIXES):
        return True
    if kl.endswith(IGNORE_KEY_SUFFIXES):
        return True
    if "_task_" in kl:
        return True
    return False


def _looks_like_aux_key(key: str, line: str) -> bool:
    kl = key.lower()
    if kl.endswith(AUX_KEY_SUFFIXES):
        return True
    if re.search(r"\b(?:is|enable|use|auto|need)_[a-z0-9_]*\s*=", line, re.IGNORECASE):
        return True
    if re.search(r"\|\|\s*['\"]?(?:true|false)['\"]?", line, re.IGNORECASE):
        return True
    if re.search(r"={2,3}\s*['\"]?(?:true|false)['\"]?", line, re.IGNORECASE):
        return True
    return False


def extract_script_keys(script_text: str) -> tuple[list[str], list[str]]:
    """Return `(cookie_keys, aux_keys)` inferred from script source."""
    body = strip_env_boilerplate(script_text)

    # Resolve top-level string constant assignments such as `const ckName = "teaMilk_data"`
    const_map: dict[str, str] = {}
    for match in re.finditer(
        r"""\b(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(['"])([^'"\n]+)\2""",
        body,
    ):
        const_map[match.group(1)] = match.group(3).strip()

    primary_keys: list[str] = []
    aux_keys: list[str] = []

    def record(raw_key: str, line: str) -> None:
        key = raw_key.strip()
        if _is_ignored_key(key):
            return
        if _looks_like_aux_key(key, line):
            if key not in aux_keys and key not in primary_keys:
                aux_keys.append(key)
        else:
            if key in aux_keys:
                aux_keys.remove(key)
            if key not in primary_keys:
                primary_keys.append(key)

    patterns = (
        re.compile(r"""process\.env\.([A-Za-z_][A-Za-z0-9_]*)"""),
        re.compile(r"""process\.env\[\s*(['"])([^'"\n]+)\1\s*\]"""),
        re.compile(r"""\$\.(?:getdata|getval|getjson)\(\s*(['"])([^'"\n]+)\1\s*\)"""),
        re.compile(r"""\$\.(?:setdata|setval|setjson)\([^,\n]+,\s*(['"])([^'"\n]+)\1\s*\)"""),
        re.compile(r"""\$prefs\.valueForKey\(\s*(['"])([^'"\n]+)\1\s*\)"""),
        re.compile(r"""\$persistentStore\.read\(\s*(['"])([^'"\n]+)\1\s*\)"""),
    )
    ident_patterns = (
        re.compile(r"""process\.env\[\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\]"""),
        re.compile(r"""\$\.(?:getdata|getval|getjson)\(\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\)"""),
        re.compile(r"""\$\.(?:setdata|setval|setjson)\([^,\n]+,\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\)"""),
        re.compile(r"""\$prefs\.valueForKey\(\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\)"""),
        re.compile(r"""\$persistentStore\.read\(\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\)"""),
    )

    for line in body.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "*", "/*")):
            continue
        for pat in patterns:
            for match in pat.finditer(line):
                key = match.group(2) if match.lastindex and match.lastindex >= 2 else match.group(1)
                record(key, line)
        for pat in ident_patterns:
            for match in pat.finditer(line):
                ident = match.group(1)
                if ident in const_map:
                    record(const_map[ident], line)

    return primary_keys, aux_keys


def extract_script_name(script_text: str, fallback_tag: str) -> str:
    header_lines = _script_header_lines(script_text)
    for line in header_lines:
        match = re.match(r"^@Description\s*[:：]\s*(.+)$", line.strip(), re.IGNORECASE)
        if match:
            desc = match.group(1).strip()
            if desc and len(desc) <= 24:
                return desc

    cleaned_tag = re.sub(
        r"(?:\s*(?:获取\s*token|获取\s*cookie|cookie|token))+$",
        "",
        fallback_tag.strip(),
        flags=re.IGNORECASE,
    ).strip()
    if cleaned_tag:
        return cleaned_tag

    env_match = re.search(r"""new\s+Env\(\s*(['"])([^'"\n]+)\1""", script_text)
    if env_match:
        return env_match.group(2).strip()
    return fallback_tag.strip() or "Unnamed Script"


def extract_script_crons(script_text: str, default_name: str) -> list[dict[str, str]]:
    tasks: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for raw_line in _script_header_lines(script_text):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        qx_match = QX_TASK_RULE.match(line)
        if qx_match:
            sched = qx_match.group("cron").strip()
            rest = qx_match.group("rest")
            tag_match = re.search(r"\btag\s*=\s*([^,]+)", rest, re.IGNORECASE)
            name = tag_match.group(1).strip() if tag_match else default_name
            key = (sched, name)
            if key not in seen:
                seen.add(key)
                tasks.append({"schedule": sched, "name": name})
            continue
        loon_match = LOON_CRON_RULE.match(line)
        if loon_match:
            sched = loon_match.group("cron").strip()
            params = loon_match.group("params")
            tag_match = re.search(
                r'\btag\s*=\s*(?:"(?P<qtag>[^"]+)"|(?P<tag>[^,]+))', params, re.IGNORECASE
            )
            name = (
                (tag_match.group("qtag") or tag_match.group("tag") or "").strip()
                if tag_match
                else default_name
            )
            key = (sched, name)
            if key not in seen:
                seen.add(key)
                tasks.append({"schedule": sched, "name": name})
    return tasks


def default_staggered_cron(app_id: str) -> str:
    digest = hashlib.sha256(app_id.encode("utf-8")).digest()
    minute = 5 + (digest[0] % 51)
    hour = 8 + (digest[1] % 2)
    return f"{minute} {hour} * * *"


def detect_runtime_mode(script_text: str) -> str:
    body = strip_env_boilerplate(script_text)
    if "$task.fetch" in body and not NODE_BRANCH_RE.search(body):
        return "qx_shim"
    return "node"


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or "script"


def _derive_slug(source_name: str, run_url: str) -> str:
    stem = Path(urlsplit(run_url).path).stem
    owner_part = re.sub(r"\([^)]*\)", "", source_name).strip()
    owner_slug = _slugify(owner_part)
    stem_slug = _slugify(stem)
    if owner_slug and stem_slug and owner_slug != stem_slug and not stem_slug.startswith(owner_slug):
        return f"{owner_slug}_{stem_slug}"
    return stem_slug or owner_slug or "script"


def build_qinglong_manifest(
    sources: list[dict[str, object]],
    rules_by_source: list[list[Rule]],
    source_texts: list[str],
    fetcher: Callable[[str], str] = fetch_source,
) -> dict[str, object]:
    apps: list[dict[str, object]] = []
    used_slugs: set[str] = set()
    script_cache: dict[str, str] = {}

    for source, rules, raw_text in zip(sources, rules_by_source, source_texts):
        if not source.get("qinglong", True):
            continue
        if not rules:
            continue

        source_name = str(source["name"])
        source_url = str(source["url"])
        source_public_url = resolve_public_url(source_url)
        script_cache[source_url] = raw_text
        script_cache[source_public_url] = raw_text

        default_platform = source.get("platform")
        default_platform = default_platform if isinstance(default_platform, str) else None
        explicit_run_url = source.get("run_url")
        explicit_run_url = str(explicit_run_url) if isinstance(explicit_run_url, str) else None

        grouped: dict[str, list[Rule]] = {}
        for rule in rules:
            target = explicit_run_url or rule.script_url
            grouped.setdefault(target, []).append(rule)

        for target_ref, group_rules in grouped.items():
            cookie_url = group_rules[0].script_url
            run_public_url = resolve_public_url(target_ref)
            base_slug = _derive_slug(source_name, run_public_url)
            slug = base_slug
            if slug in used_slugs:
                slug = f"{base_slug}_{hashlib.sha256(run_public_url.encode('utf-8')).hexdigest()[:6]}"
            used_slugs.add(slug)

            app_id = (
                str(source["app_id"]).strip()
                if len(grouped) == 1 and isinstance(source.get("app_id"), str)
                else f"ext.{slug}"
            )
            script_rel = f"qx_auto/{slug}.js"
            platform = rule_platform(group_rules[0], default_platform)
            source_mode = str(source.get("source_mode") or "boxjs_authoritative")

            filename_lower = Path(urlsplit(run_public_url).path).name.lower()
            is_cookie_only = (
                explicit_run_url is None and filename_lower.endswith(COOKIE_ONLY_SUFFIXES)
            )
            if is_cookie_only:
                task_name = (
                    str(source["task_name"]).strip()
                    if len(grouped) == 1 and isinstance(source.get("task_name"), str)
                    else extract_script_name("", group_rules[0].tag)
                )
                apps.append(
                    {
                        "app_id": app_id,
                        "name": task_name,
                        "source": source_name,
                        "platform": platform,
                        "script_rel": script_rel,
                        "cookie_url": cookie_url,
                        "run_url": run_public_url,
                        "cookie_keys": list(source.get("cookie_keys") or []),
                        "aux_keys": list(source.get("aux_keys") or []),
                        "tasks": [],
                        "cron_source": "none",
                        "runtime_mode": "unknown",
                        "source_mode": source_mode,
                        "status": "needs_run_url",
                    }
                )
                continue

            script_text = script_cache.get(target_ref) or script_cache.get(run_public_url)
            if script_text is None:
                try:
                    script_text = fetcher(target_ref)
                except (URLError, TimeoutError, OSError) as error:
                    raise RuntimeError(
                        f"Unable to fetch execution script for {source_name!r} ({target_ref}): {error}"
                    ) from error
                script_cache[target_ref] = script_text
                script_cache[run_public_url] = script_text

            auto_name = extract_script_name(script_text, group_rules[0].tag)
            task_name = (
                str(source["task_name"]).strip()
                if len(grouped) == 1 and isinstance(source.get("task_name"), str)
                else auto_name
            )

            auto_cookie_keys, auto_aux_keys = extract_script_keys(script_text)
            cookie_keys = (
                [str(k).strip() for k in source["cookie_keys"]]
                if "cookie_keys" in source
                else auto_cookie_keys
            )
            aux_keys = (
                [str(k).strip() for k in source["aux_keys"]]
                if "aux_keys" in source
                else auto_aux_keys
            )

            if "cron" in source:
                raw_tasks = _validate_cron_field(source_name, source["cron"])
                tasks = [
                    {"schedule": t["schedule"], "name": t["name"] or task_name}
                    for t in raw_tasks
                ]
                cron_source = "explicit"
            else:
                extracted_tasks = extract_script_crons(script_text, task_name)
                if extracted_tasks:
                    tasks = extracted_tasks
                    cron_source = "script_comment"
                else:
                    tasks = [{"schedule": default_staggered_cron(app_id), "name": task_name}]
                    cron_source = "auto_staggered"

            runtime_mode = detect_runtime_mode(script_text)
            status = "ready" if cookie_keys else "needs_cookie_keys"

            apps.append(
                {
                    "app_id": app_id,
                    "name": task_name,
                    "source": source_name,
                    "platform": platform,
                    "script_rel": script_rel,
                    "cookie_url": cookie_url,
                    "run_url": run_public_url,
                    "cookie_keys": cookie_keys,
                    "aux_keys": aux_keys,
                    "tasks": tasks,
                    "cron_source": cron_source,
                    "runtime_mode": runtime_mode,
                    "source_mode": source_mode,
                    "status": status,
                }
            )

    return {
        "schema_version": 1,
        "generated_by": "scripts/sync_qx_cookies.py",
        "apps": apps,
    }


def render_manifest(manifest: dict[str, object]) -> str:
    return json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"


def _source_repo_url(name: str, fallback_url: str) -> str:
    if re.fullmatch(r"[\w.-]+/[\w.-]+", name):
        return f"https://github.com/{name}"
    return resolve_public_url(fallback_url)


def _resolve_source_icons(source: dict[str, object] | None) -> list[str]:
    if not isinstance(source, dict):
        return list(BOXJS_DEFAULT_ICONS)
    raw_icons = source.get("icons")
    if isinstance(raw_icons, list) and raw_icons:
        resolved = [resolve_public_url(str(item).strip()) for item in raw_icons if str(item).strip()]
        if len(resolved) == 1:
            return [resolved[0], resolved[0]]
        if len(resolved) >= 2:
            return resolved[:2]
    raw_icon = source.get("icon")
    if isinstance(raw_icon, str) and raw_icon.strip():
        resolved_single = resolve_public_url(raw_icon.strip())
        return [resolved_single, resolved_single]
    return list(BOXJS_DEFAULT_ICONS)


def build_boxjs_subscription(
    sources: list[dict[str, object]],
    manifest: dict[str, object],
    fetcher: Callable[[str], str] = fetch_source,
) -> dict[str, object]:
    """Merge upstream BoxJS subscriptions (`boxjs_url`) with auto-generated entries from `manifest`."""
    apps: list[dict[str, object]] = []
    seen_ids: set[str] = set()
    sources_by_name: dict[str, dict[str, object]] = {}

    for source in sources:
        if not source.get("enabled", True):
            continue
        source_name = str(source.get("name") or "").strip()
        if source_name:
            sources_by_name[source_name] = source
        boxjs_url = source.get("boxjs_url")
        if not isinstance(boxjs_url, str) or not boxjs_url.strip():
            continue
        try:
            raw_text = fetcher(boxjs_url.strip())
            parsed = json.loads(raw_text)
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
            raise RuntimeError(
                f"Unable to fetch BoxJS subscription for {source_name!r} ({boxjs_url}): {error}"
            ) from error
        upstream_apps = parsed.get("apps") if isinstance(parsed, dict) else None
        if not isinstance(upstream_apps, list):
            raise ValueError(f"BoxJS subscription for {source_name!r} has no valid 'apps' list")
        for app in upstream_apps:
            if not isinstance(app, dict):
                continue
            app_id = str(app.get("id") or "").strip()
            if not app_id or app_id in seen_ids:
                continue
            seen_ids.add(app_id)
            apps.append(app)

    manifest_apps = manifest.get("apps")
    if isinstance(manifest_apps, list):
        for entry in manifest_apps:
            if not isinstance(entry, dict):
                continue
            app_id = str(entry.get("app_id") or "").strip()
            if not app_id or app_id in seen_ids:
                continue
            cookie_keys = [str(k).strip() for k in (entry.get("cookie_keys") or []) if str(k).strip()]
            aux_keys = [str(k).strip() for k in (entry.get("aux_keys") or []) if str(k).strip()]
            all_keys = list(dict.fromkeys(cookie_keys + aux_keys))
            if not all_keys:
                continue
            settings: list[dict[str, object]] = []
            for key in cookie_keys:
                settings.append(
                    {
                        "id": key,
                        "name": key,
                        "val": "",
                        "type": "textarea",
                        "autoGrow": True,
                        "rows": 3,
                        "desc": "自动抓取的 Cookie / Token（留空保存并同步 Gist 可在青龙停用该任务）",
                    }
                )
            for key in aux_keys:
                settings.append(
                    {
                        "id": key,
                        "name": key,
                        "val": False,
                        "type": "boolean",
                        "desc": "脚本辅助开关（自动从源码识别）",
                    }
                )
            source_name = str(entry.get("source") or "").strip()
            run_url = str(entry.get("run_url") or entry.get("cookie_url") or "").strip()
            seen_ids.add(app_id)
            apps.append(
                {
                    "id": app_id,
                    "name": str(entry.get("name") or app_id),
                    "keys": all_keys,
                    "settings": settings,
                    "author": source_name,
                    "repo": _source_repo_url(source_name, run_url),
                    "script": run_url,
                    "icons": _resolve_source_icons(sources_by_name.get(source_name)),
                }
            )

    return {
        "id": "beenewtree.proxy.boxjs",
        "name": "Proxy 聚合订阅",
        "author": "@beenewtree",
        "icon": "https://raw.githubusercontent.com/MaYIHEI/pin/refs/heads/main/app/paperclip-boxjs.png",
        "repo": "https://github.com/beenewtree/Proxy",
        "apps": apps,
    }


def render_boxjs(subscription: dict[str, object]) -> str:
    return json.dumps(subscription, ensure_ascii=False, indent=2) + "\n"


def _source_repo_link(name: str, source_url: str) -> str:
    if re.fullmatch(r"[\w.-]+/[\w.-]+", name):
        url = f"https://github.com/{name}"
    else:
        url = resolve_public_url(source_url)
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
    modified_table = False
    if "`sources.json`" not in file_table:
        file_table = file_table.rstrip() + "\n| `sources.json` | 外部 Cookie 规则来源配置 |"
        modified_table = True
    if "`qinglong-manifest.json`" not in file_table:
        file_table = (
            file_table.rstrip()
            + "\n| `qinglong-manifest.json` | 青龙自动联动清单（脚本 URL、Cookie 键与定时映射） |"
        )
        modified_table = True
    if "`boxjs.json`" not in file_table:
        file_table = (
            file_table.rstrip()
            + "\n| `boxjs.json` | BoxJS 聚合应用订阅（合并上游订阅与扩展脚本 Cookie 键） |"
        )
        modified_table = True
    if modified_table:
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
    source_texts: list[str] = []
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
        source_texts.append(text)
        rules_by_source.append(filter_rules(source, parsed.rules))

    rules_by_source = deduplicate_rules(rules_by_source)
    snippet = render_snippet(active_sources, parsed_sources, rules_by_source)
    readme = render_readme(README_FILE.read_text(encoding="utf-8"), active_sources, rules_by_source)
    manifest = build_qinglong_manifest(active_sources, rules_by_source, source_texts)
    boxjs = build_boxjs_subscription(active_sources, manifest)
    write_if_changed(SNIPPET_FILE, snippet)
    write_if_changed(README_FILE, readme)
    write_if_changed(MANIFEST_FILE, render_manifest(manifest))
    write_if_changed(BOXJS_FILE, render_boxjs(boxjs))


def main() -> int:
    try:
        synchronize()
    except (OSError, ValueError, RuntimeError) as error:
        print(f"sync_qx_cookies.py: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
