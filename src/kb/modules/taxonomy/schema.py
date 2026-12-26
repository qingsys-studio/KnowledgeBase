"""3×9 分类表：加载、校验、三处同步建夹与 README。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

NATURES: tuple[str, ...] = ("01-confirmed", "02-ideas", "03-clips")
CATEGORY_KEY_RE = re.compile(r"^[a-z][a-z0-9-]*$")
CATEGORIES_NAME = "categories.yaml"
CLIP_BUFFER = "00-clip-buffer"


class TaxonomyError(ValueError):
    """分类表或建类请求不合法。"""


@dataclass(frozen=True)
class Category:
    key: str
    label: str
    includes: str
    excludes: str


@dataclass(frozen=True)
class Taxonomy:
    version: int
    tie_breaker: str
    natures: dict[str, str]
    categories: dict[str, Category]

    @property
    def category_keys(self) -> tuple[str, ...]:
        return tuple(self.categories)


def load_taxonomy(root: Path) -> Taxonomy:
    path = root / CATEGORIES_NAME
    if not path.is_file():
        raise TaxonomyError(f"找不到 {CATEGORIES_NAME}")
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise TaxonomyError("categories.yaml 不是对象")
    natures = loaded.get("natures") or {}
    if set(natures) != set(NATURES):
        raise TaxonomyError("natures 必须恰好是 01-confirmed、02-ideas、03-clips")
    raw_cats = loaded.get("categories") or {}
    if not isinstance(raw_cats, dict) or not raw_cats:
        raise TaxonomyError("categories 不能为空")
    categories: dict[str, Category] = {}
    for key, body in raw_cats.items():
        _validate_category_fields(key, body if isinstance(body, dict) else {})
        categories[str(key)] = Category(
            key=str(key),
            label=str(body["label"]).strip(),
            includes=str(body["includes"]).strip(),
            excludes=str(body["excludes"]).strip(),
        )
    return Taxonomy(
        version=int(loaded.get("version") or 1),
        tie_breaker=str(loaded.get("tie_breaker") or "").strip(),
        natures={key: str(value) for key, value in natures.items()},
        categories=categories,
    )


def _validate_category_fields(key: object, body: dict) -> None:
    if not isinstance(key, str) or not CATEGORY_KEY_RE.fullmatch(key):
        raise TaxonomyError(f"分类键不合法: {key}")
    for field in ("label", "includes", "excludes"):
        value = body.get(field)
        if not isinstance(value, str) or not value.strip():
            raise TaxonomyError(f"分类 {key} 缺少边界字段 {field}")


def validate_pair(taxonomy: Taxonomy, nature: str, category: str) -> None:
    if nature not in taxonomy.natures:
        raise TaxonomyError(f"非法一级性质: {nature}")
    if category not in taxonomy.categories:
        raise TaxonomyError(f"非法二级分类: {category}")


def nature_readme(nature: str, description: str) -> str:
    flow = {
        "01-confirmed": "只放已确认事实与拍板决策。新材料先判断是否已有同主题，有则覆盖顶部结论并在底部留变更。",
        "02-ideas": "未定案。新建无明确时间则 review=今天+14 天。转为 settled/parked/done 时清空 review。不要把采集材料写成定论。",
        "03-clips": "外部参考。state: settled 只表示已归类留存。必须能回溯来源；开源 Demo 记协议与维护状态；运营视频拆开可复用动作与单方说法。",
    }
    return (
        f"# {nature}\n\n"
        f"{description}\n\n"
        f"## 流转\n\n"
        f"{flow.get(nature, '')}\n\n"
        "二级分类见根目录 `categories.yaml`。每个二级类在三个一级目录下各有同名子夹，改类必须三处同步。\n"
    )


def category_readme(nature: str, nature_text: str, category: Category) -> str:
    return (
        f"# {nature} × {category.label}\n\n"
        f"- 第一层性质：`{nature}` — {nature_text}\n"
        f"- 第二层：`{category.key}` / {category.label}\n"
        f"- 收什么：{category.includes}\n"
        f"- 不收什么：{category.excludes}\n"
        "- 三处同步：本分类在 `01-confirmed/`、`02-ideas/`、`03-clips/` 下各有同名子夹。"
        "升类或改边界时三处目录与 README 必须一起改，并更新根目录 `categories.yaml`。\n"
    )


def write_clip_buffer_readme(root: Path) -> Path:
    directory = root / CLIP_BUFFER
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "README.md"
    text = (
        "# 00-clip-buffer\n\n"
        "仅供 Obsidian Web Clipper 临时落盘。不进检索、索引、计数和待办。\n\n"
        "Cherry Studio 评审分流后移入 3×9 矩阵，或清空。不要把本夹当成定论或采集区。\n"
    )
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _dump_taxonomy(taxonomy: Taxonomy) -> str:
    categories = {
        key: {
            "label": item.label,
            "includes": item.includes,
            "excludes": item.excludes,
        }
        for key, item in taxonomy.categories.items()
    }
    payload = {
        "version": taxonomy.version,
        "tie_breaker": taxonomy.tie_breaker,
        "natures": dict(taxonomy.natures),
        "categories": categories,
    }
    return yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)


def ensure_matrix(root: Path, taxonomy: Taxonomy | None = None) -> Taxonomy:
    table = taxonomy or load_taxonomy(root)
    for nature, description in table.natures.items():
        nature_dir = root / nature
        nature_dir.mkdir(parents=True, exist_ok=True)
        (nature_dir / "README.md").write_text(
            nature_readme(nature, description), encoding="utf-8", newline="\n"
        )
        for key, category in table.categories.items():
            folder = nature_dir / key
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "README.md").write_text(
                category_readme(nature, description, category),
                encoding="utf-8",
                newline="\n",
            )
    write_clip_buffer_readme(root)
    return table


def register_category(
    root: Path,
    key: str,
    label: str,
    includes: str,
    excludes: str,
) -> Taxonomy:
    body = {"label": label, "includes": includes, "excludes": excludes}
    _validate_category_fields(key, body)
    table = load_taxonomy(root)
    if key in table.categories:
        raise TaxonomyError(f"分类已存在: {key}")
    categories = dict(table.categories)
    categories[key] = Category(key=key, label=label.strip(), includes=includes.strip(), excludes=excludes.strip())
    updated = Taxonomy(table.version, table.tie_breaker, table.natures, categories)
    path = root / CATEGORIES_NAME
    path.write_text(_dump_taxonomy(updated), encoding="utf-8", newline="\n")
    ensure_matrix(root, updated)
    return updated
