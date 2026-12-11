"""入库两级质检。第一级是确定性规则，第二级是套话占比与含金量评分。"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from kb.config import (
    BUSINESS_PARTITIONS,
    FRONTMATTER_FIELDS,
    MAX_SEARCH_BYTES,
    TEXT_SUFFIXES,
)
from kb.frontmatter import split_frontmatter
from kb.workspace import iter_files, read_text, relative_posix

HANZI_MIN = 80
HANZI_MAX = 4000
DUPLICATE_THRESHOLD = 0.80
FLUFF_RATIO_MAX = 0.20
PASS_SCORE = 7.0

FACTS_MAX = 4.0
CONCLUSION_MAX = 3.5
REUSE_MAX = 2.5

_HAN = re.compile(r"[\u4e00-\u9fff]")
_FENCE = re.compile(r"```.*?```", re.DOTALL)
_INLINE = re.compile(r"`[^`\n]+`")
_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_H2 = re.compile(r"^##\s+\S", re.MULTILINE)
_BOLD = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_VERSION = re.compile(r"\b[vV]?\d+\.\d+(?:\.\d+)?\b")
_CAUSE = re.compile(r"根因|报错|异常|Exception|Error|Traceback|失败")
_PATH_OR_COMMAND = re.compile(
    r"`[^`\n]+`|[A-Za-z]:\\|\.py\b|\.toml\b|\.ps1\b|\.md\b|\.json\b|/\w+"
)
_ACTION = re.compile(r"执行|修复|改为|运行|检查|确认|避免|删除|安装|设置|核对")
_STEPS = re.compile(r"(?m)^\d+\.\s+|```")
_REUSE = re.compile(r"适用|条件|步骤|验证|复用")
_FIELD_ORDER = ("title", "category", "status", "updated", "tags")

FLUFF_PHRASES: tuple[str, ...] = (
    "在当今快速发展的时代",
    "在当今社会",
    "随着科技的不断发展",
    "随着时代的发展",
    "综上所述",
    "总而言之",
    "众所周知",
    "不言而喻",
    "赋能",
    "抓手",
    "闭环",
    "全方位",
    "多维度",
    "深度融合",
    "高质量发展",
    "具有重要意义",
    "不可忽视",
    "持续赋能",
    "顶层设计",
    "颗粒度",
)


@dataclass
class GateReport:
    accepted: bool
    status: str
    score: float
    net_hanzi: int
    fluff_ratio: float
    dimensions: dict[str, float]
    hard_failures: list[str] = field(default_factory=list)
    defects: list[str] = field(default_factory=list)
    duplicate_of: str | None = None
    title: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "accepted": self.accepted,
            "status": self.status,
            "score": self.score,
            "net_hanzi": self.net_hanzi,
            "fluff_ratio": round(self.fluff_ratio, 4),
            "dimensions": self.dimensions,
            "hard_failures": list(self.hard_failures),
            "defects": list(self.defects),
            "duplicate_of": self.duplicate_of,
            "title": self.title,
        }


def net_hanzi(text: str) -> int:
    """剔除代码块、行内代码和 URL 后统计汉字。标点不计入汉字。"""
    cleaned = _URL.sub(" ", _INLINE.sub(" ", _FENCE.sub(" ", text)))
    return len(_HAN.findall(cleaned))


def _is_iso_date(value: object) -> bool:
    if isinstance(value, datetime):
        return True
    if isinstance(value, date):
        return True
    return isinstance(value, str) and bool(_ISO_DATE.fullmatch(value.strip()))


def _scalar(value: object) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    if re.search(r"[:#\[\]{}&*!|>%@`'\"]|^\s|\s$", text) or text.lower() in {"", "true", "false", "null", "yes", "no"}:
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return text


def _emit_field(key: str, value: object) -> list[str]:
    if key == "tags" and isinstance(value, list):
        lines = ["tags:"]
        for item in value:
            lines.append(f"  - {_scalar(item)}")
        return lines
    return [f"{key}: {_scalar(value)}"]


def render_frontmatter(data: dict[str, object]) -> str:
    lines = ["---"]
    seen: set[str] = set()
    for key in _FIELD_ORDER:
        if key not in data:
            continue
        seen.add(key)
        lines.extend(_emit_field(key, data[key]))
    for key, value in data.items():
        if key in seen:
            continue
        lines.extend(_emit_field(str(key), value))
    lines.append("---")
    return "\n".join(lines)


def complete_imported_frontmatter(text: str, *, category: str, source_name: str) -> str:
    """为 Word、Excel、PDF 转出的正文补齐五项 Frontmatter。已有字段保持不变。"""
    parsed = split_frontmatter(text)
    data: dict[str, object] = {}
    body = text
    if parsed.present and not parsed.invalid:
        data = dict(parsed.data)
        body = parsed.body
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        heading = re.search(r"^#{1,6}\s+(.+?)\s*$", body, re.MULTILINE)
        data["title"] = heading.group(1).strip() if heading else Path(source_name).stem or "导入笔记"
    current_category = data.get("category")
    if not isinstance(current_category, str) or not current_category.strip():
        data["category"] = category
    current_status = data.get("status")
    if not isinstance(current_status, str) or not current_status.strip():
        data["status"] = "active"
    if data.get("updated") in (None, ""):
        data["updated"] = date.today().isoformat()
    tags = data.get("tags")
    if not isinstance(tags, list) or not tags or not all(isinstance(item, str) and item.strip() for item in tags):
        suffix = Path(source_name).suffix.lower().lstrip(".") or "import"
        data["tags"] = ["imported", suffix]
    if body and not body.startswith("\n"):
        body = "\n" + body
    return render_frontmatter(data) + body


def complete_frontmatter(
    text: str,
    *,
    category: str,
    status: str = "active",
    updated: str | None = None,
) -> str:
    """只补缺失的 category、status、updated。不改已有 title 与 tags。"""
    parsed = split_frontmatter(text)
    if parsed.invalid:
        return text
    data: dict[str, object] = dict(parsed.data) if parsed.present else {}
    current_category = data.get("category")
    if not isinstance(current_category, str) or not current_category.strip():
        data["category"] = category
    current_status = data.get("status")
    if not isinstance(current_status, str) or not current_status.strip():
        data["status"] = status
    if data.get("updated") in (None, ""):
        data["updated"] = updated or date.today().isoformat()
    body = parsed.body if parsed.present else text
    if body and not body.startswith("\n"):
        body = "\n" + body
    return render_frontmatter(data) + body


def force_status(text: str, status: str) -> str:
    parsed = split_frontmatter(text)
    if parsed.invalid:
        data: dict[str, object] = {"status": status}
        body = text if not text.startswith("\n") else text
        prefix = "\n" if body and not body.startswith("\n") else ""
        return render_frontmatter(data) + prefix + body
    data = dict(parsed.data) if parsed.present else {}
    data["status"] = status
    body = parsed.body if parsed.present else text
    if body and not body.startswith("\n"):
        body = "\n" + body
    return render_frontmatter(data) + body


def document_title(text: str, fallback: str = "未命名笔记") -> str:
    parsed = split_frontmatter(text)
    title = parsed.data.get("title") if parsed.present and not parsed.invalid else None
    if isinstance(title, str) and title.strip():
        return title.strip()
    source = parsed.body if parsed.present else text
    match = re.search(r"^#{1,6}\s+(.+?)\s*$", source, re.MULTILINE)
    if match:
        return match.group(1).strip()
    return fallback


def _frontmatter_failures(text: str) -> list[str]:
    parsed = split_frontmatter(text)
    if parsed.invalid:
        return ["YAML Frontmatter 无法解析"]
    if not parsed.present:
        return [f"缺少必填字段 {field}" for field in FRONTMATTER_FIELDS]
    failures: list[str] = []
    for name in FRONTMATTER_FIELDS:
        value = parsed.data.get(name)
        if name == "tags":
            if not isinstance(value, list) or not value or not all(isinstance(item, str) and item.strip() for item in value):
                failures.append("缺少必填字段 tags")
            continue
        if name == "updated":
            if not _is_iso_date(value):
                failures.append("updated 必须是 YYYY-MM-DD")
            continue
        if not isinstance(value, str) or not value.strip():
            failures.append(f"缺少必填字段 {name}")
    return failures


def _structure_failures(body: str) -> list[str]:
    failures: list[str] = []
    if _H2.search(body) is None:
        failures.append("正文缺少二级标题（##）")
    if not any(_bold_is_conclusion(item) for item in _BOLD.findall(body)):
        failures.append("正文缺少加粗核心结论句")
    return failures


def _bold_is_conclusion(inner: str) -> bool:
    text = inner.strip()
    return len(_HAN.findall(text)) >= 8 or len(text) >= 12


def _paragraphs(body: str) -> list[str]:
    stripped = _FENCE.sub("\n", body)
    blocks: list[str] = []
    for block in re.split(r"\n\s*\n", stripped):
        lines = []
        for line in block.splitlines():
            if re.match(r"^#{1,6}\s+\S", line.strip()):
                continue
            lines.append(line)
        text = "\n".join(lines).strip()
        if text:
            blocks.append(text)
    return blocks


def fluff_ratio(body: str) -> float:
    blocks = _paragraphs(body)
    if not blocks:
        return 0.0
    hollow = 0
    for block in blocks:
        if not any(phrase in block for phrase in FLUFF_PHRASES):
            continue
        residual = block
        for phrase in FLUFF_PHRASES:
            residual = residual.replace(phrase, "")
        if _VERSION.search(residual) or _CAUSE.search(residual) or _PATH_OR_COMMAND.search(residual):
            continue
        if re.search(r"\d", residual):
            continue
        hollow += 1
    return hollow / len(blocks)


def _tokens(text: str) -> dict[str, int]:
    chars = [char for char in text if "\u4e00" <= char <= "\u9fff" or char.isalnum()]
    counts: dict[str, int] = {}
    if len(chars) < 2:
        for char in chars:
            counts[char] = counts.get(char, 0) + 1
        return counts
    for index in range(len(chars) - 1):
        gram = chars[index] + chars[index + 1]
        counts[gram] = counts.get(gram, 0) + 1
    return counts


def _cosine(left: dict[str, int], right: dict[str, int], idf_of) -> float:
    dot = left_norm = right_norm = 0.0
    for term in set(left) | set(right):
        weight_left = left.get(term, 0) * idf_of(term)
        weight_right = right.get(term, 0) * idf_of(term)
        dot += weight_left * weight_right
        left_norm += weight_left * weight_left
        right_norm += weight_right * weight_right
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / math.sqrt(left_norm * right_norm)


def _library_bodies(root: Path) -> list[tuple[str, str]]:
    documents: list[tuple[str, str]] = []
    root_resolved = root.resolve()
    if not root_resolved.is_dir():
        return documents
    for path in iter_files(root_resolved):
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        relative = relative_posix(root_resolved, path)
        zone = relative.split("/", 1)[0] if "/" in relative else ""
        if zone not in BUSINESS_PARTITIONS:
            continue
        try:
            if path.stat().st_size > MAX_SEARCH_BYTES:
                continue
        except OSError:
            continue
        text = read_text(path)
        if text is None:
            continue
        parsed = split_frontmatter(text)
        body = parsed.body if parsed.present else text
        documents.append((relative, _FENCE.sub(" ", body)))
    return documents


def find_duplicate(body: str, root: Path | None) -> tuple[str | None, float]:
    if root is None:
        return None, 0.0
    library = _library_bodies(root)
    if not library:
        return None, 0.0
    document_frequency: dict[str, int] = {}
    vectors = []
    for relative, text in library:
        counts = _tokens(text)
        vectors.append((relative, counts))
        for term in counts:
            document_frequency[term] = document_frequency.get(term, 0) + 1
    total = len(vectors)
    query = _tokens(_FENCE.sub(" ", body))

    def idf_of(term: str) -> float:
        return math.log((total + 1) / (document_frequency.get(term, 0) + 1)) + 1.0

    best_path: str | None = None
    best_score = 0.0
    for relative, counts in vectors:
        score = _cosine(query, counts, idf_of)
        if score > best_score:
            best_score = score
            best_path = relative
    if best_path is not None and best_score >= DUPLICATE_THRESHOLD:
        return best_path, best_score
    return None, best_score


def _score_facts(body: str) -> tuple[float, list[str]]:
    score = 0.0
    missing: list[str] = []
    if _VERSION.search(body):
        score += 1.6
    else:
        missing.append("未见版本号或数据锚点")
    if _CAUSE.search(body):
        score += 1.2
    else:
        missing.append("未见报错根因或异常名称")
    if _PATH_OR_COMMAND.search(body):
        score += 0.8
    else:
        missing.append("未见路径、文件或命令")
    if re.search(r"\d", body):
        score += 0.4
    return min(FACTS_MAX, round(score, 1)), missing


def _score_conclusion(body: str) -> tuple[float, list[str]]:
    score = 0.0
    missing: list[str] = []
    if any(_bold_is_conclusion(item) for item in _BOLD.findall(body)):
        score += 1.5
    else:
        missing.append("加粗结论不够明确")
    if _ACTION.search(body):
        score += 1.0
    else:
        missing.append("缺少可执行动作")
    if _STEPS.search(body):
        score += 1.0
    else:
        missing.append("缺少步骤或命令块")
    return min(CONCLUSION_MAX, round(score, 1)), missing


def _score_reuse(body: str, text: str) -> tuple[float, list[str]]:
    score = 0.0
    missing: list[str] = []
    headings = len(_H2.findall(body))
    if headings >= 2:
        score += 1.0
    elif headings == 1:
        score += 0.4
        missing.append("二级标题少于 2 个，复用结构偏弱")
    else:
        missing.append("缺少可复用的章节结构")
    parsed = split_frontmatter(text)
    tags = parsed.data.get("tags") if parsed.present else None
    tag_count = len(tags) if isinstance(tags, list) else 0
    if tag_count >= 2:
        score += 0.8
    elif tag_count == 1:
        score += 0.3
        missing.append("标签少于 2 个")
    else:
        missing.append("缺少标签，不利于跨任务检索")
    if _REUSE.search(body):
        score += 0.7
    else:
        missing.append("未写明适用条件或验证方式")
    return min(REUSE_MAX, round(score, 1)), missing


def assess_for_ingest(text: str, library_root: Path | None = None) -> GateReport:
    parsed = split_frontmatter(text)
    body = parsed.body if parsed.present and not parsed.invalid else text
    hard = _frontmatter_failures(text)
    hard.extend(_structure_failures(body))
    count = net_hanzi(body)
    if count < HANZI_MIN:
        hard.append(f"净汉字 {count}，低于 {HANZI_MIN}")
    elif count > HANZI_MAX:
        hard.append(f"净汉字 {count}，超过 {HANZI_MAX}")

    ratio = fluff_ratio(body)
    facts, fact_gaps = _score_facts(body)
    conclusion, conclusion_gaps = _score_conclusion(body)
    reuse, reuse_gaps = _score_reuse(body, text)
    score = round(min(10.0, facts + conclusion + reuse), 1)
    dimensions = {"facts": facts, "conclusion": conclusion, "reuse": reuse}

    defects: list[str] = list(hard)
    if ratio > FLUFF_RATIO_MAX:
        defects.append(f"空洞套话段落占比 {ratio:.0%}，超过 {FLUFF_RATIO_MAX:.0%}")
    if facts < FACTS_MAX * 0.6:
        defects.append("事实与版本/数据锚点不足：" + "、".join(fact_gaps))
    if conclusion < CONCLUSION_MAX * 0.6:
        defects.append("结论明确性或可操作性不足：" + "、".join(conclusion_gaps))
    if reuse < REUSE_MAX * 0.6:
        defects.append("跨任务长期复用价值不足：" + "、".join(reuse_gaps))
    if score < PASS_SCORE:
        defects.append(f"含金量 {score}/10，低于 {PASS_SCORE:.0f}")

    duplicate_of, _similarity = find_duplicate(body, library_root)
    if duplicate_of is not None:
        defects.append(f"与已有文档相似度超过 {DUPLICATE_THRESHOLD:.0%}：{duplicate_of}")
        return GateReport(
            accepted=False,
            status="DUPLICATE",
            score=score,
            net_hanzi=count,
            fluff_ratio=ratio,
            dimensions=dimensions,
            hard_failures=hard,
            defects=defects,
            duplicate_of=duplicate_of,
            title=document_title(text),
        )

    accepted = not hard and ratio <= FLUFF_RATIO_MAX and score >= PASS_SCORE
    return GateReport(
        accepted=accepted,
        status="ACCEPTED" if accepted else "PENDING_REVIEW",
        score=score,
        net_hanzi=count,
        fluff_ratio=ratio,
        dimensions=dimensions,
        hard_failures=hard,
        defects=[] if accepted else defects,
        duplicate_of=None,
        title=document_title(text),
    )
