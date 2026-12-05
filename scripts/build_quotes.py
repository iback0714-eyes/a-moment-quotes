"""
A Moment 문구 빌드

reports/*.md 안의 <!-- amoment-quotes --> JSON 블록(Pickle 주간 리포트)과
data/reader_submissions.json 을 읽어 dist/quotes.json 에 새 문구만 추가한다.

규칙
- 이미 dist 에 있는 문구는 건드리지 않는다 (수정은 dist/quotes.json 을 직접 고친다).
- data/blocklist.json 에 있는 id 는 다시 들어오지 않는다 (지운 문구가 옛 리포트에서 되살아나는 것 방지).
- 리포트 문구는 원문·원문 링크·작가 사망 연도가 있어야 하고, 사망 연도가 1962년 이하(한국 기준 저작권 만료)여야 한다.
- 탈락한 문구는 이유를 로그와 Actions 요약에 남긴다.
- 새 문구가 하나라도 들어가면 version +1. 변화가 없으면 파일을 다시 쓰지 않는다.
- 표준 라이브러리만 사용.
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
SUBMISSIONS = ROOT / "data" / "reader_submissions.json"
BLOCKLIST = ROOT / "data" / "blocklist.json"
OUT = ROOT / "dist" / "quotes.json"

MARKER = "<!-- amoment-quotes -->"
KST = timezone(timedelta(hours=9))

MIN_LEN = 8
MAX_LEN = 45                 # 오버레이 한 화면 기준 상한
MAX_EXPLANATION = 120
PD_DEATH_YEAR_MAX = 1962     # 한국: 1962년 이전 사망 작가는 보호기간 만료
NEAR_DUP = 0.80              # 글자 2-gram 자카드 유사도

CATEGORIES = {"철학", "위로", "동기부여", "인생"}
QUOTE_TYPES = {"EXACT_QUOTE", "TRANSLATION", "PARAPHRASE", "SUMMARY", "EDITOR_NOTE"}
FORBIDDEN = [
    re.compile(r"(광고|홍보|할인|쿠폰|도박|성인|구독|클릭)"),
    re.compile(r"[!?]{2,}"),
]

logs: list[str] = []


def log(msg: str) -> None:
    print(msg)
    logs.append(msg)


# ---------------- 텍스트 도구 ----------------

def clean(text) -> str:
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    return t.strip("\"'“”‘’").strip()


def compact(text: str) -> str:
    return re.sub(r"[^0-9a-zA-Z가-힣À-ɏͰ-Ͽ一-鿿]", "", (text or "").lower())


def make_id(original: str, display: str) -> str:
    base = compact(original) or compact(display)
    return "q_" + hashlib.sha1(base.encode("utf-8")).hexdigest()[:10]


def grams(text: str) -> set[str]:
    c = compact(text)
    return {c[i:i + 2] for i in range(len(c) - 1)} if len(c) > 1 else {c}


def similar(a: str, b: str) -> float:
    ga, gb = grams(a), grams(b)
    return len(ga & gb) / len(ga | gb) if ga and gb else 0.0


# ---------------- 입력 읽기 ----------------

def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        log(f"! {path.name} JSON 형식 오류: {e}")
        return default


def extract_blocks(md: str) -> list[dict]:
    out = []
    for part in md.split(MARKER)[1:]:
        m = re.search(r"```json\s*(\{.*?\})\s*```", part, re.S)
        if not m:
            log("  ! 마커 뒤에 ```json 블록이 없음")
            continue
        try:
            out.append(json.loads(m.group(1)))
        except json.JSONDecodeError as e:
            log(f"  ! JSON 형식 오류: {e}")
    return out


# ---------------- 검증 ----------------

def common_checks(display: str, explanation: str, category: str) -> str | None:
    if not (MIN_LEN <= len(display) <= MAX_LEN):
        return f"길이 {len(display)}자 (허용 {MIN_LEN}~{MAX_LEN}자)"
    if "\n" in display:
        return "줄바꿈 포함"
    for p in FORBIDDEN:
        if p.search(display):
            return "금칙어/과한 문장부호"
    if len(explanation) > MAX_EXPLANATION:
        return f"해설 {len(explanation)}자 (최대 {MAX_EXPLANATION}자)"
    if category not in CATEGORIES:
        return f"카테고리 '{category}' (허용: {', '.join(sorted(CATEGORIES))})"
    return None


def from_report(raw: dict, report_name: str) -> tuple[dict | None, str | None]:
    display = clean(raw.get("displayText"))
    original = clean(raw.get("originalText"))
    author = clean(raw.get("author"))
    source_title = clean(raw.get("sourceTitle"))
    source_url = clean(raw.get("sourceUrl"))
    explanation = clean(raw.get("explanation"))
    category = clean(raw.get("category"))
    lang = clean(raw.get("originalLanguage")) or "ko"
    qtype = clean(raw.get("quoteType")).upper() or ("EXACT_QUOTE" if lang == "ko" else "TRANSLATION")

    missing = [k for k, v in {
        "displayText": display, "originalText": original, "author": author,
        "sourceTitle": source_title, "sourceUrl": source_url, "explanation": explanation,
    }.items() if not v]
    if missing:
        return None, "필수 항목 없음: " + ", ".join(missing)
    if not re.match(r"https?://", source_url):
        return None, "sourceUrl 이 링크가 아님"
    if qtype not in QUOTE_TYPES:
        return None, f"quoteType '{qtype}' 오류"

    death = raw.get("authorDeathYear")
    try:
        death = int(death)
    except (TypeError, ValueError):
        return None, "authorDeathYear 없음/숫자 아님 (권리 확인 불가)"
    if death > PD_DEATH_YEAR_MAX:
        return None, f"작가 사망 {death}년 → 한국에서 아직 저작권 보호 중"

    reason = common_checks(display, explanation, category)
    if reason:
        return None, reason

    return {
        "id": make_id(original, display),
        "quoteType": qtype,
        "displayText": display,
        "originalText": original,
        "originalLanguage": lang,
        "author": author,
        "authorDeathYear": death,
        "sourceTitle": source_title,
        "sourceReference": clean(raw.get("sourceReference")),
        "sourceUrl": source_url,
        "explanation": explanation,
        "category": category,
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
        "addedFrom": report_name,
    }, None


def from_submission(raw: dict) -> tuple[dict | None, str | None]:
    display = clean(raw.get("text") or raw.get("displayText"))
    author = clean(raw.get("author"))
    explanation = clean(raw.get("explanation"))
    category = clean(raw.get("category")) or "위로"
    if not display or not author:
        return None, "text/author 없음"
    if not explanation:
        return None, "explanation 없음"
    reason = common_checks(display, explanation, category)
    if reason:
        return None, reason
    return {
        "id": make_id("", display),
        "quoteType": "EXACT_QUOTE",
        "displayText": display,
        "originalText": None,
        "originalLanguage": "ko",
        "author": author,
        "sourceTitle": "A Moment 독자 추천",
        "sourceReference": clean(raw.get("sourceReference")) or "독자 추천 문구",
        "explanation": explanation,
        "category": category,
        "rightsStatus": "reader_submission",
        "reviewStatus": "approved",
        "addedFrom": "reader_submissions.json",
    }, None


# ---------------- 메인 ----------------

def main() -> int:
    doc = load_json(OUT, None)
    if not doc or not isinstance(doc.get("quotes"), list):
        log("! dist/quotes.json 을 읽지 못함 — 기존 카탈로그 없이 덮어쓰지 않도록 중단")
        return 1

    quotes: list[dict] = doc["quotes"]
    blocked = set(load_json(BLOCKLIST, {"ids": []}).get("ids", []))
    ids = {q["id"] for q in quotes}
    keys = {compact(q.get("displayText", "")) for q in quotes} | {
        compact(q.get("originalText") or "") for q in quotes if q.get("originalText")}
    texts = [q.get("displayText", "") for q in quotes]

    def try_add(item: dict | None, reason: str | None, label: str) -> bool:
        if not item:
            log(f"  - 탈락 '{label}': {reason}")
            return False
        if item["id"] in blocked:
            return False  # 일부러 지운 문구, 조용히 건너뜀
        if item["id"] in ids:
            return False  # 이미 있음 (리포트를 다시 읽을 때마다 생기므로 로그 생략)
        if compact(item["displayText"]) in keys or (item.get("originalText") and compact(item["originalText"]) in keys):
            log(f"  = 중복 '{label}': 같은 문구가 이미 있음")
            return False
        near = next((t for t in texts if similar(item["displayText"], t) >= NEAR_DUP), None)
        if near:
            log(f"  = 유사 '{label}': '{near}' 와 거의 같음")
            return False
        quotes.append(item)
        ids.add(item["id"])
        keys.add(compact(item["displayText"]))
        if item.get("originalText"):
            keys.add(compact(item["originalText"]))
        texts.append(item["displayText"])
        log(f"  + 추가 '{item['displayText']}' — {item['author']}")
        return True

    added = 0
    for f in sorted(REPORTS.glob("*.md")) if REPORTS.exists() else []:
        blocks = extract_blocks(f.read_text(encoding="utf-8"))
        if not blocks:
            continue
        log(f"## {f.name}")
        for block in blocks:
            for raw in block.get("quotes") or []:
                item, reason = from_report(raw, f.name)
                added += try_add(item, reason, clean(raw.get("displayText")) or "(빈 문구)")

    subs = load_json(SUBMISSIONS, [])
    if subs:
        log("## reader_submissions.json")
        for raw in subs:
            item, reason = from_submission(raw)
            added += try_add(item, reason, clean(raw.get("text") or raw.get("displayText")) or "(빈 문구)")

    if added:
        doc["version"] = int(doc.get("version", 1)) + 1
        doc["updatedAt"] = datetime.now(KST).strftime("%Y-%m-%d")
        doc["quotes"] = quotes
        OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        log(f"quotes.json 갱신: +{added}편 → 총 {len(quotes)}편, version {doc['version']}")
    else:
        log(f"새 문구 없음 (총 {len(quotes)}편, version {doc.get('version')})")

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as s:
            s.write("### A Moment 문구 빌드\n\n```\n" + "\n".join(logs) + "\n```\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
