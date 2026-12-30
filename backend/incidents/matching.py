from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import re
import unicodedata

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .policy import MATCH_VERSION, MATCH_WEIGHTS


class RankingUnavailable(Exception):
    pass


def normalize(value):
    text = unicodedata.normalize("NFKC", value or "").casefold()
    text = re.sub(r"\bwi[\s\u2010-\u2015-]*fi\b", "wifi", text)
    return " ".join(text.split())


@dataclass(frozen=True)
class Evidence:
    kind: str
    id: str
    title: str
    description: str = ""
    category: str = ""
    subcategory: str = ""
    location: str = ""
    activity: datetime | None = None
    service: str = ""

    @property
    def text(self):
        return normalize(f"{self.title} {self.description}")

    @property
    def fingerprint(self):
        context = [self.text, *map(normalize, (self.category, self.subcategory, self.location, self.service))]
        return hashlib.sha256(json.dumps(context, ensure_ascii=False).encode()).hexdigest()


def same_known(left, right):
    left, right = normalize(left), normalize(right)
    if left in ("", "other") or right in ("", "other"):
        return None
    return float(left == right)


def category_similarity(left, right):
    left, right = normalize(left), normalize(right)
    return float(left == right) if left and right else None


def _is_word_char(char):
    return char == "_" or unicodedata.category(char)[0] in ("L", "M", "N")


def tokenize_text(text):
    tokens = []
    buffer = []
    length = len(text)
    index = 0
    while index < length:
        char = text[index]
        if _is_word_char(char):
            buffer.append(char)
        elif char in ("-", ".") and buffer and index + 1 < length and _is_word_char(text[index + 1]):
            buffer.append(char)
        elif buffer:
            tokens.append("".join(buffer))
            buffer.clear()
        index += 1
    if buffer:
        tokens.append("".join(buffer))
    return tokens


def location_similarity(left, right):
    left, right = normalize(left), normalize(right)
    if not left or not right:
        return None
    if left == right:
        return 1.0
    areas = [set(re.split(r"\s*[-–—,;/>\n]\s*", location)) - {""}
             for location in (left, right)]
    return 0.5 if areas[0] & areas[1] else 0.0


def score_components(values):
    available = {name: weight for name, weight in MATCH_WEIGHTS.items() if values[name] is not None}
    total = sum(available.values())
    components = {
        name: {"value": values[name], "weight": weight,
               "points": 100 * values[name] * weight / total if name in available else None}
        for name, weight in MATCH_WEIGHTS.items()
    }
    return sum(component["points"] or 0 for component in components.values()), components


def match_band(score):
    if score >= 85:
        return "bulk_confirmation"
    if score >= 65:
        return "review"
    return "keep_separate"


def rank_matches(query, candidates):
    """Fit one candidate corpus, transform the incoming report, and score each row."""
    candidates = [candidate for candidate in candidates
                  if (candidate.kind, candidate.id) != (query.kind, query.id)]
    if not candidates:
        return []

    # Keep match-v1 TF weighting (no sublinear_tf shift and no generic stop-words) so
    # negations, error codes, building names and fixture scores remain unchanged.
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2), tokenizer=tokenize_text, token_pattern=None,
        lowercase=False, max_features=10000,
    )
    analyzer = vectorizer.build_analyzer()
    has_text = [bool(analyzer(candidate.text)) for candidate in candidates]
    query_has_text = bool(analyzer(query.text))
    similarities = [None] * len(candidates)
    if query_has_text and any(has_text):
        try:
            corpus = vectorizer.fit_transform(candidate.text for candidate in candidates)
            scores = cosine_similarity(vectorizer.transform([query.text]), corpus)[0]
        except (ValueError, RuntimeError, MemoryError) as error:
            raise RankingUnavailable() from error
        similarities = [min(1.0, float(score)) if present else None for score, present in zip(scores, has_text)]

    matches = []
    for candidate, text in zip(candidates, similarities):
        time = None
        if query.activity and candidate.activity:
            distance = abs((query.activity - candidate.activity).total_seconds()) / 3600
            time = max(0.0, 1 - distance / 24)
        service_conflict = same_known(query.service, candidate.service) == 0
        score, components = score_components({
            "text": text, "category": category_similarity(query.category, candidate.category),
            "subcategory": same_known(query.subcategory, candidate.subcategory),
            "location": location_similarity(query.location, candidate.location), "time": time,
        })
        band = match_band(score)
        reason_flags = []
        if text is None:
            reason_flags.append("missing_text")
            if band == "bulk_confirmation":
                band = "review"
        if service_conflict:
            reason_flags.append("service_conflict")
        matches.append({
            "kind": candidate.kind, "id": candidate.id, "score": score, "band": band,
            "components": components, "version": MATCH_VERSION, "service_conflict": service_conflict,
            "reason_flags": reason_flags,
            "requires_individual_review": text is None or service_conflict,
        })
    matches.sort(key=lambda match: (
        match["components"]["text"]["value"] is None, -match["score"], match["id"], match["kind"]
    ))
    for match, alternative in zip(matches, matches[1:]):
        if (match["components"]["text"]["value"] is not None
                and alternative["components"]["text"]["value"] is not None
                and alternative["score"] >= 65 and match["score"] - alternative["score"] < 5):
            match["requires_individual_review"] = True
            alternative["requires_individual_review"] = True
    return matches
