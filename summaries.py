"""Short source-based summaries for CampusGuide's chat."""
import re


SUMMARY_REQUEST = re.compile(
    r"^(?:(?:can|could|would) you\s+)?(?:please\s+)?"
    r"(?:(?:give me|show me|write|make|provide|create)\s+(?:a |the )?(?:brief |short )?)?"
    r"(?:summari[sz]e|summary|summarization|summarisation|tl;?dr|sum up)\b"
    r"(?:\s+of\b)?[\s,:-]*(.*)$", re.I | re.S,
)
PRIOR_SOURCE = re.compile(
    r"(?:(?:this|that|it|the above|the previous|the last)(?:\s+(?:answer|response|page|source|notice|information))?)?"
    r"(?:\s+for me)?[\s.?!]*", re.I,
)
SENTENCE_BREAK = re.compile(
    r"(?<=[.!?。！？])(?<!\bDr\.)(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bProf\.)"
    r"(?<!\bSt\.)(?<!\b[A-Z]\.)(?<!\be\.g\.)(?<!\bi\.e\.)\s+", re.I,
)


def page_text(main):
    """Keep inline text together and retain table headings beside their values."""
    lines = []
    for block in main.select("h1, h2, h3, h4, p, li, tr"):
        if block.find_parent(["p", "li", "tr"]) or block.find(["li", "tr"]):
            continue
        if block.name == "tr":
            cells = [cell.get_text(" ", strip=True) for cell in block.select(":scope > th, :scope > td")]
            texts = " | ".join(cells)
            table = block.find_parent("table")
            headers = table.select_one("tr") if table else None
            if headers and headers != block:
                labels = [h.get_text(" ", strip=True) for h in headers.select("th")]
                if len(labels) == len(cells) and all(labels):
                    texts = "; ".join(f"{label}: {value}" for label, value in zip(labels, cells))
        else:
            texts = block.get_text(" ", strip=True)
        if texts:
            lines.append(" ".join(texts.split()))
    return "\n".join(lines)[:12000] or "\n".join(main.stripped_strings)[:12000]


def key_points(text, keywords=()):
    """Rank complete statements, then present up to three in their original order."""
    candidates = []
    for line in text.splitlines():
        for sentence in SENTENCE_BREAK.split(line.strip()):
            sentence = " ".join(sentence.split()).strip("• ")
            sentence = re.sub(r"\s+([,.;:!?])", r"\1", sentence)
            sentence = re.sub(r"\s+([’']s\b)", r"\1", sentence)
            if not 5 <= len(sentence.split()) <= 65 or "http" in sentence.lower():
                continue
            if re.search(r"cookie|all rights reserved|skip to|javascript|privacy policy|toggle menu|sign up for our newsletter", sentence, re.I):
                continue
            words = set(re.findall(r"\w+", sentence.casefold()))
            relevant = sum(term in sentence.casefold() for term in keywords)
            detail = bool(re.search(r"\d|\b(must|required|eligible|deadline|apply|award)\b", sentence, re.I))
            score = 3 * min(relevant, 2) + 2 * detail + int(sentence.endswith((".", "!", "?")))
            candidates.append((score, len(candidates), sentence, words))
    selected = []
    for item in sorted(candidates, key=lambda c: (-c[0], c[1])):
        words = item[3]
        if any(len(words & other[3]) / max(len(words | other[3]), 1) > .65 for other in selected):
            continue
        selected.append(item)
        if len(selected) == 3:
            break
    return [c[2] for c in sorted(selected, key=lambda c: c[1])]
