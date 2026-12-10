#!/usr/bin/env python3
"""Print SES commands and concise help from the canonical command catalog."""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
import re
import sys
import unicodedata
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "commands" / "command-catalog.json"
_ANSI_RE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|.)")


def _sanitize_terminal_text(text: str) -> str:
    stripped = _ANSI_RE.sub("", text)
    normalized = "".join(
        " " if ch in "\t\r\n\u2028\u2029" else ch
        for ch in stripped
    )
    return "".join(
        ch for ch in normalized
        if unicodedata.category(ch) not in {"Cc", "Cf"}
    )


def _validate_safe_package_path(rel: str, field: str, index: int) -> None:
    if "\\" in rel or any(unicodedata.category(ch) in {"Cc", "Cf"} for ch in rel):
        raise ValueError(f"SES command catalog task_routes[{index}].{field} contains an unsafe path.")
    pure = PurePosixPath(rel)
    if pure.is_absolute() or ".." in pure.parts or not pure.parts or any(part in {"", "."} for part in rel.split("/")):
        raise ValueError(f"SES command catalog task_routes[{index}].{field} contains an unsafe path.")


TOPIC_ALIASES = {
    "frontend": "ui-mobile",
    "mobile": "ui-mobile",
    "accessibility": "ui-mobile",
    "ui": "ui-mobile",
    "architecture": "design",
    "testing": "verification",
    "tests": "verification",
    "benchmark": "verification",
    "evidence": "security",
    "quality-gates": "quality",
}
GROUP_TITLES = {"ui-mobile": "UI / Mobile"}


def load_catalog() -> Dict[str, Any]:
    try:
        data = json.loads(CATALOG.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read SES command catalog: {type(exc).__name__}: {exc}") from exc
    if (not isinstance(data, dict) or type(data.get("schema_version")) is not int
            or data.get("schema_version") != 1 or not isinstance(data.get("task_routes"), list)
            or not data["task_routes"]):
        raise ValueError("SES command catalog has an unsupported or malformed structure.")

    seen_ids = set()
    seen_commands = set()
    for index, route in enumerate(data["task_routes"]):
        if not isinstance(route, dict):
            raise ValueError(f"SES command catalog task_routes[{index}] must be an object.")
        for field in ("id", "command", "group", "summary"):
            value = route.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"SES command catalog task_routes[{index}].{field} must be a non-empty string.")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", route["id"]):
            raise ValueError(f"SES command catalog task_routes[{index}].id is invalid.")
        normalized_command = route["command"].strip().casefold()
        if route["id"] in seen_ids or normalized_command in seen_commands:
            raise ValueError(f"SES command catalog contains a duplicate route at task_routes[{index}].")
        seen_ids.add(route["id"])
        seen_commands.add(normalized_command)
        if "references" not in route:
            raise ValueError(f"SES command catalog task_routes[{index}].references is required.")
        for field in ("references", "scripts"):
            value = route.get(field, [])
            if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
                raise ValueError(f"SES command catalog task_routes[{index}].{field} must be an array of non-empty strings.")
            for rel in value:
                _validate_safe_package_path(rel, field, index)
    return data


def _filter_routes(routes: List[dict], topic: str) -> List[dict]:
    normalized_topic = TOPIC_ALIASES.get(topic.strip().lower(), topic.strip().lower())
    if not normalized_topic:
        return list(routes)
    matching_groups = [route for route in routes if normalized_topic == route["group"].lower()]
    if matching_groups:
        matched_groups = {route["group"] for route in matching_groups}
        return [route for route in routes if route["group"] in matched_groups]
    exact_matches = [route for route in routes if normalized_topic == route["command"].lower()]
    if exact_matches:
        return exact_matches
    prefix_matches = [route for route in routes if route["command"].lower().startswith(normalized_topic + " ")]
    if prefix_matches:
        return prefix_matches
    return [route for route in routes if normalized_topic in route["command"].lower()]


def render_help(topic: str = "") -> str:
    catalog = load_catalog()
    routes = catalog["task_routes"]
    filtered_routes = _filter_routes(routes, topic)
    safe_topic = _sanitize_terminal_text(topic)
    lines = [
        "SES — Software Engineering System", "", "Entry points:",
        "  ses       Main engineering Skill and task router",
        "  ses-help  Help Skill: list routes, native invocation and file guidance", "",
        "Usage:", "  python -I scripts/ses_cli.py help [topic]",
        "  Select/invoke ses, then provide a task route (for example: security audit)", "",
        "Task routes:",
    ]
    groups: Dict[str, List[dict]] = {}
    for route in filtered_routes:
        groups.setdefault(route["group"], []).append(route)
    command_width = max((len(_sanitize_terminal_text(route["command"])) for route in filtered_routes), default=0) + 2
    for group, items in groups.items():
        group_label = _sanitize_terminal_text(GROUP_TITLES.get(group, group.title()))
        lines.append(f"\n{group_label}")
        for item in items:
            cmd = _sanitize_terminal_text(item["command"])
            summary = _sanitize_terminal_text(item["summary"])
            lines.append(f"  {cmd:<{command_width}}{summary}")
            refs = [_sanitize_terminal_text(ref) for ref in item.get("references", [])]
            if refs:
                lines.append("    refs: " + ", ".join(refs))
    if safe_topic and not filtered_routes:
        available = sorted({_sanitize_terminal_text(route["group"]) for route in routes}
                           | {_sanitize_terminal_text(route["command"]) for route in routes})
        lines.extend(["", f"No task route matched topic: {safe_topic}", "Topics include: " + ", ".join(available) + "."])
    lines.extend(["", "Host invocation differs; see references/platform-adapters.md.",
                  "Subroutes are task arguments to ses, not separate native slash commands."])
    return "\n".join(lines)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    help_parser = sub.add_parser("help", help="List SES tasks and references")
    help_parser.add_argument("topic", nargs="?", default="")
    help_parser.add_argument("--json", action="store_true", help="Print the command catalogue as JSON (filtered when a topic is supplied)")
    args = parser.parse_args(argv)
    try:
        if args.json:
            catalog = load_catalog()
            filtered = _filter_routes(catalog["task_routes"], args.topic)
            catalog["task_routes"] = filtered
            if args.topic.strip() and not filtered:
                safe_topic = _sanitize_terminal_text(args.topic)
                catalog = {
                    **catalog,
                    "matched": False,
                    "query": safe_topic,
                    "message": f"No task route matched topic: {safe_topic}",
                }
            print(json.dumps(catalog, indent=2, ensure_ascii=False))
        else:
            print(render_help(args.topic))
    except ValueError as exc:
        print(f"SES CLI: {_sanitize_terminal_text(str(exc))}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
