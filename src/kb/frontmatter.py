"""YAML Frontmatter 切分。索引与校验共用。"""

from __future__ import annotations

from dataclasses import dataclass

import yaml


@dataclass(frozen=True)
class Frontmatter:
    present: bool
    invalid: bool
    data: dict
    body: str


def split_frontmatter(text: str) -> Frontmatter:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return Frontmatter(False, False, {}, text)
    for index in range(1, len(lines)):
        if lines[index].strip() != "---":
            continue
        raw = "\n".join(lines[1:index])
        body = "\n".join(lines[index + 1 :])
        if body.startswith("\n"):
            body = body[1:]
        try:
            loaded = yaml.safe_load(raw)
        except yaml.YAMLError:
            return Frontmatter(True, True, {}, body)
        if loaded is None:
            loaded = {}
        if not isinstance(loaded, dict):
            return Frontmatter(True, True, {}, body)
        return Frontmatter(True, False, loaded, body)
    return Frontmatter(False, False, {}, text)
