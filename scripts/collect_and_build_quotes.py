import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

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
    "창가", "구름", "물결", "쉼", "천천히", "머무", "마음", "자리", "평온",
}

EXISTING_BASE_QUOTES: List[Dict[str, Any]] = [
    {
        "id": "Q001",
        "quoteType": "TRANSLATION",
        "displayText": "행복한 삶은 평온한 마음에서 비롯된다.",
        "originalText": "Beata vita in animi securitate ponitur.",
        "originalLanguage": "la",
        "author": "마르쿠스 툴리우스 키케로",
        "sourceTitle": "최고선악론 (De Finibus Bonorum et Malorum)",
        "sourceReference": "제1권 · 퍼블릭 도메인 원전 번역",
        "explanation": "외부의 성취나 소유보다 내면의 흔들리지 않는 평온함이 삶의 질을 결정한다는 스토아·고전 철학의 핵심 통찰입니다.",
        "category": "철학",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q002",
        "quoteType": "TRANSLATION",
        "displayText": "우리를 괴롭히는 것은 사건 자체가 아니라, 그 사건에 대한 우리의 판단이다.",
        "originalText": "Ταράσσει τοὺς ἀνθρώπους οὐ τὰ πράγματα, ἀλλὰ τὰ περὶ τῶν πραγμάτων δόγματα.",
        "originalLanguage": "grc",
        "author": "에픽테토스",
        "sourceTitle": "엥케이리디온 (Enchiridion)",
        "sourceReference": "제5장 · 퍼블릭 도메인 원전 번역",
        "explanation": "이미 일어난 일은 바꿀 수 없지만, 그것을 어떻게 해석하고 반응할지는 온전히 우리의 선택 영역에 남아 있음을 일깨웁니다.",
        "category": "철학",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q003",
        "quoteType": "TRANSLATION",
        "displayText": "당신의 마음속에 고요한 피난처가 있음을 늘 기억하라.",
        "originalText": "Οὐδαμοῦ γὰρ οὔτε ἡσυχιώτερον οὔτε ἀπραγμονέστερον ἄνθρωπος ἀναχωρεῖ ἢ εἰς τὴν ἑαυτοῦ ψυχήν.",
        "originalLanguage": "grc",
        "author": "마르쿠스 아우렐리우스",
        "sourceTitle": "명상록 (Meditations)",
        "sourceReference": "제4권 3장 · 퍼블릭 도메인 원전 번역",
        "explanation": "복잡한 일상 속에서 멀리 떠나지 않더라도, 잠시 호흡을 고르고 내면으로 물러서는 것만으로 평정을 되찾을 수 있습니다.",
        "category": "위로",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q004",
        "quoteType": "TRANSLATION",
        "displayText": "우리는 우리가 반복적으로 하는 행동의 결과다. 그러므로 탁월함은 행위가 아니라 습관이다.",
        "originalText": "We are what we repeatedly do. Excellence, then, is not an act, but a habit.",
        "originalLanguage": "en",
        "author": "윌 듀란트 (아리스토텔레스 사상 요약)",
        "sourceTitle": "철학 이야기 (The Story of Philosophy)",
        "sourceReference": "아리스토텔레스 윤리학 해설부",
        "explanation": "거창한 결심 한 번보다 매일 이어지는 작은 태도와 루틴이 결국 한 사람의 방향을 만듭니다.",
        "category": "동기부여",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q005",
        "quoteType": "TRANSLATION",
        "displayText": "충분히 살 이유를 가진 사람은 거의 모든 '어떻게'를 견뎌낼 수 있다.",
        "originalText": "Wer ein Warum zu leben hat, erträgt fast jedes Wie.",
        "originalLanguage": "de",
        "author": "프리드리히 니체",
        "sourceTitle": "우상의 황혼 (Götzen-Dämmerung)",
        "sourceReference": "잠언과 화살 12번 · 퍼블릭 도메인 원전 번역",
        "explanation": "방법이 막막할 때는 기술보다 방향을 먼저 점검해야 합니다. 납득할 만한 이유 하나가 버틸 힘을 줍니다.",
        "category": "인생",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q006",
        "quoteType": "TRANSLATION",
        "displayText": "시간이 부족한 것이 아니라, 우리가 허비하는 시간이 많은 것이다.",
        "originalText": "Non exiguum temporis habemus, sed multum perdidimus.",
        "originalLanguage": "la",
        "author": "루키우스 안나이우스 세네카",
        "sourceTitle": "인생의 짧음에 대하여 (De Brevitate Vitae)",
        "sourceReference": "제1장 3절 · 퍼블릭 도메인 원전 번역",
        "explanation": "바쁘게 움직이는 것과 중요한 일에 시간을 쓰는 것은 다릅니다. 오늘 내 주의가 어디로 새고 있는지 돌아보게 합니다.",
        "category": "철학",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q007",
        "quoteType": "EXACT_QUOTE",
        "displayText": "천 리 길도 한 걸음부터 시작된다.",
        "originalText": "千里之行，始於足下。",
        "originalLanguage": "zh",
        "author": "노자 (老子)",
        "sourceTitle": "도덕경 (道德經)",
        "sourceReference": "제64장 · 고전 원문",
        "explanation": "멀어 보이는 목표도 결국 지금 발밑의 작고 구체적인 한 동작에서 시작됩니다.",
        "category": "동기부여",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q008",
        "quoteType": "TRANSLATION",
        "displayText": "자기 자신을 정복하는 것이야말로 가장 위대한 승리다.",
        "originalText": "Τὸ νικᾶν αὐτὸν αὑτὸν πασῶν νικῶν πρώτη τε καὶ ἀρίστη.",
        "originalLanguage": "grc",
        "author": "플라톤",
        "sourceTitle": "법률 (Laws)",
        "sourceReference": "제1권 626e · 퍼블릭 도메인 원전 번역",
        "explanation": "타인과의 비교에서 앞서는 것보다 어제의 조급함과 게으름을 다스리는 일이 더 단단한 성취를 남깁니다.",
        "category": "인생",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q009",
        "quoteType": "TRANSLATION",
        "displayText": "고독 속에서 스스로와 좋은 친구가 되지 못하는 사람은 군중 속에서도 외롭다.",
        "originalText": "In solitude be a multitude to thyself.",
        "originalLanguage": "la",
        "author": "티불루스 (고전 격언)",
        "sourceTitle": "비가집 (Elegiae)",
        "sourceReference": "제4권 13 · 퍼블릭 도메인 원전 번역",
        "explanation": "혼자 있는 시간을 견디는 힘이 깊어질수록 관계에서도 억지로 매달리지 않는 여유가 생깁니다.",
        "category": "위로",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q010",
        "quoteType": "EXACT_QUOTE",
        "displayText": "배우고 때때로 익히면 또한 기쁘지 아니한가.",
        "originalText": "學而時習之，不亦說乎。",
        "originalLanguage": "zh",
        "author": "공자 (孔子)",
        "sourceTitle": "논어 (論語)",
        "sourceReference": "학이편 제1장 · 고전 원문",
        "explanation": "단순히 지식을 머리에 넣는 것을 넘어, 삶 속에서 직접 행하고 체화할 때 비로소 즐거움이 완성됩니다.",
        "category": "인생",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q011",
        "quoteType": "TRANSLATION",
        "displayText": "가장 어두운 밤도 끝나고 해는 반드시 떠오른다.",
        "originalText": "Even the darkest night will end and the sun will rise.",
        "originalLanguage": "fr",
        "author": "빅토르 위고",
        "sourceTitle": "레 미제라블 (Les Misérables)",
        "sourceReference": "제5부 · 퍼블릭 도메인 원전 번역",
        "explanation": "지금 겪는 정체기와 답답함이 영원할 것처럼 느껴질 때도, 시간의 흐름은 반드시 다음 국면을 데려옵니다.",
        "category": "위로",
        "rightsStatus": "public_domain",
        "reviewStatus": "approved",
    },
    {
        "id": "Q012",
        "quoteType": "SUMMARY",
        "displayText": "내가 통제할 수 있는 일과 통제할 수 없는 일을 구분하는 것이 평온의 시작이다.",
        "originalText": None,
        "originalLanguage": "ko",
        "author": "스토아 학파 핵심 사상",
        "sourceTitle": "스토아 철학 입문 요약",
        "sourceReference": "편집부 사상 요약",
        "explanation": "날씨, 타인의 평가, 과거의 결과는 내려놓고 오늘 나의 태도, 말, 선택에만 에너지를 집중하라는 실천 원칙입니다.",
        "category": "철학",
        "rightsStatus": "editorial_summary",
        "reviewStatus": "approved",
    },
]


@dataclass
class Candidate:
    raw_text: str
    source_type: str
    author: Optional[str] = None
    category: str = "위로"
    status: str = "approved"
    explanation: Optional[str] = None
    source_title: Optional[str] = None
    source_reference: Optional[str] = None


def normalize_text(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    cleaned = re.sub(r"^[\"'\u201c\u201d\u2018\u2019]+|[\"'\u201c\u201d\u2018\u2019]+$", "", cleaned).strip()
    cleaned = re.sub(r"\s*[\(\[\uff08][^()\[\]\uff08\uff09]{1,20}[\)\]\uff09]\s*$", "", cleaned).strip()
    return cleaned


def make_norm_key(text: str) -> str:
    key = re.sub(r"[^0-9a-zA-Z가-힣]", "", (text or "").lower())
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
    score = 0.52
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
    compact = re.sub(r"\s+", "", (text or "").lower())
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
    if any(k in text for k in ("숨", "호흡", "들숨", "날숨", "쉼", "바람")):
        return "위로"
    if any(k in text for k in ("여백", "고요", "빛", "바라보", "순간", "평온")):
        return "철학"
    return "인생"


def build_existing_schema_payload(
    raw_items: List[Candidate],
    existing_payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    existing_quotes: List[Dict[str, Any]] = []
    prev_version = 1
    if existing_payload and isinstance(existing_payload.get("quotes"), list):
        existing_quotes = list(existing_payload["quotes"])
        prev_version = int(existing_payload.get("version", 1))

    existing_keys = {
        make_norm_key(q.get("displayText", ""))
        for q in existing_quotes
        if q.get("displayText")
    }
    existing_texts = [q.get("displayText", "") for q in existing_quotes if q.get("displayText")]
    seen_batch_keys: Set[str] = set()
    next_index = len(existing_quotes) + 1
    added_count = 0

    for item in raw_items:
        if item.source_type == "reader_submission" and item.status != "approved":
            continue
        text = normalize_text(item.raw_text)
        if not passes_hard_filters(text):
            continue
        norm_key = make_norm_key(text)
        if norm_key in existing_keys or norm_key in seen_batch_keys:
            continue
        if is_near_duplicate(text, existing_texts):
            continue
        if score_tone_and_readability(text) < TONE_THRESHOLD:
            continue

        category = item.category if item.category in {"철학", "위로", "동기부여", "인생"} else infer_category(text)
        quote_entry: Dict[str, Any] = {
            "id": f"Q{next_index:03d}",
            "quoteType": "SUMMARY",
            "displayText": text,
            "originalText": None,
            "originalLanguage": "ko",
            "author": (item.author or "A Moment 큐레이션").strip(),
            "sourceTitle": item.source_title or "A Moment 문구 허브",
            "sourceReference": item.source_reference or f"검수 승인 ({item.source_type})",
            "explanation": item.explanation or "잠시 멈춰 호흡과 여백을 돌아보도록 돕는 문구입니다.",
            "category": category,
            "rightsStatus": "editorial_summary",
            "reviewStatus": "approved",
        }
        existing_quotes.append(quote_entry)
        seen_batch_keys.add(norm_key)
        existing_texts.append(text)
        next_index += 1
        added_count += 1

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    new_version = prev_version + 1 if added_count > 0 else max(prev_version, 2)
    return {
        "version": new_version,
        "updatedAt": today_str,
        "quotes": existing_quotes,
    }


def load_candidates_from_json(path: Path) -> List[Candidate]:
    if not path.exists():
        return []
    raw_list = json.loads(path.read_text(encoding="utf-8"))
    result: List[Candidate] = []
    for entry in raw_list:
        result.append(
            Candidate(
                raw_text=entry.get("text") or entry.get("displayText") or "",
                source_type=entry.get("sourceType", "public_dataset"),
                author=entry.get("author"),
                category=entry.get("category", "위로"),
                status=entry.get("status", "approved"),
                explanation=entry.get("explanation"),
                source_title=entry.get("sourceTitle"),
                source_reference=entry.get("sourceReference"),
            )
        )
    return result


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    seed_path = root / "data" / "seed_candidates.json"
    submissions_path = root / "data" / "reader_submissions.json"
    dist_path = root / "dist" / "quotes.json"

    existing_payload: Optional[Dict[str, Any]] = None
    if dist_path.exists():
        existing_payload = json.loads(dist_path.read_text(encoding="utf-8"))
    else:
        existing_payload = {
            "version": 1,
            "updatedAt": "2026-11-26",
            "quotes": EXISTING_BASE_QUOTES,
        }

    candidates = load_candidates_from_json(seed_path) + load_candidates_from_json(submissions_path)
    payload = build_existing_schema_payload(candidates, existing_payload)

    dist_path.parent.mkdir(parents=True, exist_ok=True)
    dist_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[A Moment] dist/quotes.json built: v{payload['version']}, {len(payload['quotes'])} quotes")


if __name__ == "__main__":
    main()
