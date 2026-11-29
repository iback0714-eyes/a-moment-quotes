import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

# 가독성 최적화 길이 기준 (공백 포함)
MIN_LEN = 10
MAX_LEN = 36
IDEAL_MIN_LEN = 16
IDEAL_MAX_LEN = 32

TONE_THRESHOLD = 0.65
SIMILARITY_THRESHOLD = 0.85

FORBIDDEN_PATTERNS = [
    r"(?i)(광고|홍보|할인|무료쿠폰|도박|성인|구독|클릭)",
    r"[!]{2,}|[?]{2,}",
]

CALM_KEYWORDS = {
    "숨", "호흡", "멈춤", "여백", "지금", "순간", "고요", "바람",
    "빛", "그림자", "걸음", "기다림", "내려놓", "바라보", "조용", "온기",
    "창가", "구름", "물결", "쉼", "천천히", "머무", "마음", "자리",
}


@dataclass
class QuoteItem:
    id: str
    text: str
    author: str
    category: str
    length: int
    sourceType: str
    updatedAt: str


@dataclass
class Candidate:
    raw_text: str
    source_type: str  # "public_dataset" | "ai_seed" | "reader_submission"
    author: Optional[str] = None
    category: str = "stillness"
    status: str = "pending"
    tone_score: float = 0.0
    norm_key: str = ""
    quote_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def normalize_text(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    cleaned = re.sub(r'^[\"\'“”‘’]+|[\"\'“”‘’]+$', "", cleaned).strip()
    cleaned = re.sub(r"\s*[\(\[（][^()\[\]（）]{1,20}[\)\]）]\s*$", "", cleaned).strip()
    return cleaned


def make_norm_key(text: str) -> str:
    key = re.sub(r"[^0-9a-zA-Z가-힣]", "", text.lower())
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def passes_hard_filters(text: str) -> bool:
    if not (MIN_LEN <= len(text) <= MAX_LEN):
        return False
    if "\n" in text or "\r" in text:
        return False
    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, text):
            return False
    return True


def score_tone_and_readability(text: str) -> float:
    score = 0.5
    keyword_hits = sum(1 for kw in CALM_KEYWORDS if kw in text)
    score += min(keyword_hits * 0.12, 0.36)

    if IDEAL_MIN_LEN <= len(text) <= IDEAL_MAX_LEN:
        score += 0.12

    clause_splits = len(re.findall(r"[,·/]", text))
    score -= min(clause_splits * 0.08, 0.24)

    if re.search(r"(다\.|음\.|함\.|길\.|빛\.|공간\.|순간\.|마음\.)$", text):
        score += 0.08

    return max(0.0, min(1.0, round(score, 3)))


def char_ngrams(text: str, n: int = 2) -> Set[str]:
    compact = re.sub(r"\s+", "", text.lower())
    if len(compact) < n:
        return {compact} if compact else set()
    return {compact[i : i + n] for i in range(len(compact) - n + 1)}


def jaccard_similarity(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def is_near_duplicate(text: str, existing_texts: List[str]) -> bool:
    target_grams = char_ngrams(text, n=2)
    for prev in existing_texts:
        if jaccard_similarity(target_grams, char_ngrams(prev, n=2)) >= SIMILARITY_THRESHOLD:
            return True
    return False


def infer_category(text: str) -> str:
    if any(k in text for k in ("숨", "호흡", "들숨", "날숨")):
        return "breath"
    if any(k in text for k in ("쉼", "멈춤", "잠시", "놓", "기다림")):
        return "rest"
    if any(k in text for k in ("바라보", "시선", "창", "하늘", "풍경", "빛")):
        return "perspective"
    return "stillness"


def build_quotes_payload(
    raw_items: List[Candidate],
    existing_payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    existing_items = existing_payload.get("items", []) if existing_payload else []
    existing_keys = {make_norm_key(item["text"]) for item in existing_items}
    existing_texts = [item["text"] for item in existing_items]

    merged_items: List[Dict[str, Any]] = list(existing_items)
    seen_batch_keys: Set[str] = set()

    for item in raw_items:
        text = normalize_text(item.raw_text)
        if not passes_hard_filters(text):
            continue

        norm_key = make_norm_key(text)
        if norm_key in existing_keys or norm_key in seen_batch_keys:
            continue

        if is_near_duplicate(text, existing_texts):
            continue

        tone = score_tone_and_readability(text)
        if tone < TONE_THRESHOLD:
            continue

        if item.source_type == "reader_submission" and item.status != "approved":
            continue

        quote = QuoteItem(
            id=f"q_{norm_key[:10]}",
            text=text,
            author=(item.author or "").strip(),
            category=infer_category(text),
            length=len(text),
            sourceType=item.source_type,
            updatedAt=item.created_at,
        )
        merged_items.append(asdict(quote))
        seen_batch_keys.add(norm_key)
        existing_texts.append(text)

    now_iso = datetime.now(timezone.utc).isoformat()
    return {
        "schemaVersion": 1,
        "updatedAt": now_iso,
        "constraints": {
            "minLength": MIN_LEN,
            "maxLength": MAX_LEN,
            "idealRange": [IDEAL_MIN_LEN, IDEAL_MAX_LEN],
        },
        "totalCount": len(merged_items),
        "items": merged_items,
    }


def load_candidates_from_json(path: Path) -> List[Candidate]:
    if not path.exists():
        return []
    raw_list = json.loads(path.read_text(encoding="utf-8"))
    candidates = []
    for entry in raw_list:
        candidates.append(
            Candidate(
                raw_text=entry.get("text", ""),
                source_type=entry.get("sourceType", "public_dataset"),
                author=entry.get("author"),
                status=entry.get("status", "approved"),
            )
        )
    return candidates


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    seed_path = root / "data" / "seed_candidates.json"
    submissions_path = root / "data" / "reader_submissions.json"
    dist_path = root / "dist" / "quotes.json"

    existing_payload = None
    if dist_path.exists():
        existing_payload = json.loads(dist_path.read_text(encoding="utf-8"))

    candidates = load_candidates_from_json(seed_path) + load_candidates_from_json(submissions_path)
    payload = build_quotes_payload(candidates, existing_payload)

    dist_path.parent.mkdir(parents=True, exist_ok=True)
    dist_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[A Moment] quotes.json updated: {payload['totalCount']} items -> {dist_path}")


if __name__ == "__main__":
    main()
