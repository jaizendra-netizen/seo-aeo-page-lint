"""Page rules. Every rule is a function (doc, cfg) -> list[Finding]."""
import re
from dataclasses import dataclass, field

QUESTION_START = ("what", "why", "how", "when", "where", "who", "which", "can", "does", "do", "is", "are", "should", "will")
GENERIC_LINK_TEXT = {"click here", "here", "read more", "learn more", "this link", "link", "more"}

DEFAULTS = {
    "title_min": 20, "title_max": 60,
    "description_min": 70, "description_max": 160,
    "answer_min_words": 15, "answer_max_words": 60,
    "max_paragraph_words": 120,
    "min_question_headings": 2,
}


@dataclass
class Finding:
    rule: str
    severity: str  # error | warn | info
    message: str
    line: int = 0


@dataclass
class Doc:
    meta: dict = field(default_factory=dict)
    lines: list = field(default_factory=list)       # body lines
    offset: int = 0                                 # line offset of body (front matter size)

    def headings(self):
        out, fence = [], False
        for i, ln in enumerate(self.lines):
            if ln.strip().startswith("```"):
                fence = not fence
            if fence:
                continue
            m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", ln)
            if m:
                out.append((len(m.group(1)), m.group(2), i + 1 + self.offset))
        return out

    def paragraphs(self):
        """(text, first line number) for prose paragraphs; skips code, headings, lists, tables, quotes."""
        paras, cur, start, fence = [], [], 0, False
        def flush():
            nonlocal cur
            if cur:
                paras.append((" ".join(cur), start))
                cur = []
        for i, ln in enumerate(self.lines):
            s = ln.strip()
            if s.startswith("```"):
                flush(); fence = not fence; continue
            if fence:
                continue
            if not s or s.startswith(("#", "-", "*", "+", ">", "|", "<")) or re.match(r"^\d+[.)]\s", s):
                flush(); continue
            if not cur:
                start = i + 1 + self.offset
            cur.append(s)
        flush()
        return paras


def parse(text):
    """Split optional YAML-ish front matter (key: value lines) from the body."""
    meta, lines, offset = {}, text.splitlines(), 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                for ln in lines[1:j]:
                    if ":" in ln:
                        k, v = ln.split(":", 1)
                        meta[k.strip().lower()] = v.strip().strip("\"'")
                offset, lines = j + 1, lines[j + 1:]
                break
    return Doc(meta, lines, offset)


def words(s):
    return len(re.findall(r"\b[\w'-]+\b", s))


def r_title(doc, cfg):
    title = doc.meta.get("title")
    if not title:
        h1 = [h for h in doc.headings() if h[0] == 1]
        title = h1[0][1] if h1 else ""
        if not title:
            return [Finding("title", "error", "no title in front matter and no H1")]
    n = len(title)
    if n > cfg["title_max"]:
        return [Finding("title", "warn", f"title is {n} characters; keep it at or under {cfg['title_max']} so it is not cut in results")]
    if n < cfg["title_min"]:
        return [Finding("title", "warn", f"title is only {n} characters; say what the page is about")]
    return []


def r_description(doc, cfg):
    d = doc.meta.get("description")
    if not d:
        return [Finding("description", "warn", "no `description:` in front matter")]
    n = len(d)
    if n > cfg["description_max"] or n < cfg["description_min"]:
        return [Finding("description", "warn", f"description is {n} characters; aim for {cfg['description_min']}-{cfg['description_max']}")]
    return []


def r_h1(doc, cfg):
    h1 = [h for h in doc.headings() if h[0] == 1]
    if len(h1) == 0:
        return [Finding("single-h1", "error", "page has no H1")]
    if len(h1) > 1:
        return [Finding("single-h1", "error", f"page has {len(h1)} H1 headings; use one", h1[1][2])]
    return []


def r_heading_order(doc, cfg):
    out, prev = [], 0
    for lvl, text, ln in doc.headings():
        if prev and lvl > prev + 1:
            out.append(Finding("heading-order", "warn", f"H{lvl} '{text}' follows H{prev}; do not skip levels", ln))
        prev = lvl
    return out


def r_answer_first(doc, cfg):
    """The first paragraph after the H1 should answer the page's question in a short block."""
    heads = doc.headings()
    h1 = next((h for h in heads if h[0] == 1), None)
    after = h1[2] if h1 else doc.offset
    paras = [p for p in doc.paragraphs() if p[1] > after]
    if not paras:
        return [Finding("answer-first", "warn", "no paragraph found under the H1")]
    text, ln = paras[0]
    n = words(text)
    if n < cfg["answer_min_words"] or n > cfg["answer_max_words"]:
        return [Finding("answer-first", "warn", f"opening paragraph is {n} words; give the direct answer in {cfg['answer_min_words']}-{cfg['answer_max_words']}", ln)]
    return []


def r_questions(doc, cfg):
    qs = [h for h in doc.headings() if h[0] >= 2 and (h[1].rstrip().endswith("?") or h[1].lower().split(" ")[0] in QUESTION_START and h[1].endswith("?"))]
    if len(qs) < cfg["min_question_headings"]:
        return [Finding("question-headings", "info", f"{len(qs)} question headings; pages that answer real questions usually carry at least {cfg['min_question_headings']}")]
    return []


def r_images(doc, cfg):
    out, fence = [], False
    for i, ln in enumerate(doc.lines):
        if ln.strip().startswith("```"):
            fence = not fence
        if fence:
            continue
        for m in re.finditer(r"!\[([^\]]*)\]\(([^)]*)\)", ln):
            if not m.group(1).strip():
                out.append(Finding("image-alt", "error", f"image {m.group(2)[:50]} has no alt text", i + 1 + doc.offset))
    return out


def r_links(doc, cfg):
    out, fence = [], False
    for i, ln in enumerate(doc.lines):
        if ln.strip().startswith("```"):
            fence = not fence
        if fence:
            continue
        for m in re.finditer(r"(?<!!)\[([^\]]*)\]\(([^)]*)\)", ln):
            if m.group(1).strip().lower() in GENERIC_LINK_TEXT:
                out.append(Finding("link-text", "warn", f"generic link text '{m.group(1)}' -> {m.group(2)[:50]}", i + 1 + doc.offset))
            if not m.group(2).strip():
                out.append(Finding("link-text", "error", f"empty link target for '{m.group(1)}'", i + 1 + doc.offset))
    return out


def r_paragraph_length(doc, cfg):
    return [Finding("paragraph-length", "info", f"paragraph is {words(t)} words; passages under {cfg['max_paragraph_words']} are easier to quote", ln)
            for t, ln in doc.paragraphs() if words(t) > cfg["max_paragraph_words"]]


def r_schema(doc, cfg):
    body = "\n".join(doc.lines)
    if "application/ld+json" in body or re.search(r'"@context"\s*:\s*"https?://schema\.org', body):
        return []
    return [Finding("schema", "info", "no JSON-LD block found in the page source")]


RULES = {
    "title": r_title, "description": r_description, "single-h1": r_h1, "heading-order": r_heading_order,
    "answer-first": r_answer_first, "question-headings": r_questions, "image-alt": r_images,
    "link-text": r_links, "paragraph-length": r_paragraph_length, "schema": r_schema,
}


def lint(text, cfg=None, disable=()):
    c = dict(DEFAULTS, **(cfg or {}))
    doc = parse(text)
    out = []
    for name, fn in RULES.items():
        if name not in disable:
            out.extend(fn(doc, c))
    order = {"error": 0, "warn": 1, "info": 2}
    return sorted(out, key=lambda f: (order[f.severity], f.line))
