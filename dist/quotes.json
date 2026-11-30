import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_FILE = ROOT / "dist" / "quotes.json"
CANDIDATE_FILES = [
    ROOT / "data" / "seed_candidates.json",
    ROOT / "data" / "reader_submissions.json",
]

MIN_LEN = 10
MAX_LEN = 36
FORBIDDEN_RE = re.compile(r"(광고|홍보|할인|무료|도박|성인|구독|클릭|검수 대기|예시 문구)")

# 자동 확장용 문장 조합 풀 (외부 API 없이도 매주 새 조합 후보를 생성)
OPENERS = [
    "조용한 아침에",
    "바쁜 걸음 멈추고",
    "창밖 바람을 느끼며",
    "어깨 힘을 풀고",
    "지금 이 순간에",
    "흔들리는 마음을 가라앉히고",
]

ENDINGS = [
    "한 번 깊게 숨을 쉽니다.",
    "오늘의 여백을 넓혀 봅니다.",
    "서두르지 않고 한 걸음 갑니다.",
    "내 안의 고요를 다시 만납니다.",
    "가벼운 마음으로 하루를 엽니다.",
    "스쳐 가는 생각을 내려놓습니다.",
]

DEFAULT_QUOTES = [
    {
        "id": "Q001",
        "quoteType": "SUMMARY",
        "displayText": "잠시 멈춰 서서 숨을 고릅니다.",
        "originalText": None,
        "originalLanguage": "ko",
        "author": "A Moment",
        "sourceTitle": "무음 명상 문구",
        "sourceReference": "기본 문구",
        "explanation": "분주한 흐름 속에서 호흡을 가다듬는 짧은 문장입니다.",
        "category": "위로",
        "rightsStatus": "editorial_summary",
        "reviewStatus": "approved",
    }
]


def clean_text(text: str) -> str:
    return " ".join((text or "").strip().split())


def norm_hash(text: str) -> str:
    compact = re.sub(r"[^0-9a-zA-Z가-힣]", "", clean_text(text).lower())
    return hashlib.sha256(compact.encode("utf-8")).hexdigest()


def passes_auto_filter(text: str) -> bool:
    if not (MIN_LEN <= len(text) <= MAX_LEN):
        return False
    if FORBIDDEN_RE.search(text):
        return False
    return True


def load_existing_payload() -> dict:
    if DIST_FILE.exists():
        try:
            data = json.loads(DIST_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("quotes"), list) and data["quotes"]:
                return data
        except Exception:
            pass
    return {
        "version": 1,
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "quotes": DEFAULT_QUOTES,
    }


def load_file_candidates(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    items = raw.get("quotes", raw) if isinstance(raw, dict) else raw
    return items if isinstance(items, list) else []


def generate_auto_candidates() -> list[dict]:
    generated = []
    for opener in OPENERS:
        for ending in ENDINGS:
            sentence = clean_text(f"{opener} {ending}")
            if passes_auto_filter(sentence):
                generated.append({
                    "text": sentence,
                    "sourceType": "auto_generator",
                    "author": "A Moment 자동 수집",
                    "category": "위로",
                })
    return generated


def main() -> None:
    payload = load_existing_payload()
    quotes = list(payload["quotes"])
    seen_hashes = {
        norm_hash(str(q.get("displayText") or q.get("text") or ""))
        for q in quotes
        if clean_text(str(q.get("displayText") or q.get("text") or ""))
    }

    raw_pool: list[dict] = []
    for file_path in CANDIDATE_FILES:
        for item in load_file_candidates(file_path):
            if isinstance(item, dict):
                raw_pool.append(item)
    raw_pool.extend(generate_auto_candidates())

    added = 0
    for item in raw_pool:
        text = clean_text(str(item.get("displayText") or item.get("text") or ""))
        if not text or not passes_auto_filter(text):
            continue
        h = norm_hash(text)
        if h in seen_hashes:
            continue
        seen_hashes.add(h)
        added += 1
        quotes.append({
            "id": f"Q{len(quotes) + 1:03d}",
            "quoteType": "SUMMARY",
            "displayText": text,
            "originalText": None,
            "originalLanguage": "ko",
            "author": clean_text(str(item.get("author") or "A Moment 자동 수집")),
            "sourceTitle": clean_text(str(item.get("sourceTitle") or "A Moment 문구 허브")),
            "sourceReference": clean_text(str(item.get("sourceReference") or f"자동 검수 통과 ({item.get('sourceType', 'auto')})")),
            "explanation": clean_text(str(item.get("explanation") or "잠시 멈춰 호흡과 여백을 돌아보도록 돕는 문구입니다.")),
            "category": clean_text(str(item.get("category") or "위로")),
            "rightsStatus": "editorial_summary",
            "reviewStatus": "approved",
        })

    if added > 0 or not DIST_FILE.exists():
        DIST_FILE.parent.mkdir(parents=True, exist_ok=True)
        out = {
            "version": int(payload.get("version", 1)) + (1 if added > 0 else 0),
            "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "quotes": quotes,
        }
        DIST_FILE.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Total quotes: {len(quotes)}, Added: {added}")


if __name__ == "__main__":
    main()
