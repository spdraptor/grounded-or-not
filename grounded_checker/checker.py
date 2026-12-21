"""Deterministic claim-level groundedness checker for support policy answers."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Iterable, List, Optional, Sequence, Set, Tuple

STOPWORDS: Set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "can", "could", "did", "do", "does", "for", "from", "had", "has", "have",
    "he", "her", "here", "him", "his", "how", "i", "if", "in", "into", "is",
    "it", "its", "just", "may", "me", "might", "more", "most", "my", "of",
    "on", "or", "our", "out", "over", "she", "should", "so", "some", "such",
    "than", "that", "the", "their", "them", "then", "there", "these", "they",
    "this", "those", "to", "too", "under", "up", "us", "very", "was", "we",
    "were", "what", "when", "where", "which", "while", "who", "will", "with",
    "would", "you", "your", "also", "still", "even", "any", "all",
}

NEGATION_TOKENS: Set[str] = {
    "no", "not", "never", "none", "cannot", "cant", "wont", "dont", "doesnt",
    "isnt", "arent", "without", "excluded", "exclude", "ineligible",
    "prohibited", "forbidden", "unable",
}

# Pairs of opposite polarity words common in support policies.
ANTONYM_PAIRS: Tuple[Tuple[str, str], ...] = (
    ("refundable", "non-refundable"),
    ("refundable", "nonrefundable"),
    ("eligible", "ineligible"),
    ("included", "excluded"),
    ("free", "paid"),
    ("free", "fee"),
    ("allowed", "prohibited"),
    ("allowed", "not"),
    ("valid", "invalid"),
    ("available", "unavailable"),
    ("transferable", "non-transferable"),
)

# Simple synonym normalization so minor wording differences still match.
CANONICAL_MAP = {
    "reimbursement": "refund",
    "reimburse": "refund",
    "reimbursed": "refund",
    "refunded": "refund",
    "refunds": "refund",
    "returning": "return",
    "returned": "return",
    "returns": "return",
    "items": "item",
    "products": "item",
    "product": "item",
    "orders": "order",
    "customers": "customer",
    "buyers": "customer",
    "buyer": "customer",
    "working": "business",
    "shipping": "ship",
    "shipment": "ship",
    "shipments": "ship",
    "delivery": "ship",
    "days": "day",
    "hours": "hour",
    "weeks": "week",
    "months": "month",
    "cards": "card",
    "receipts": "receipt",
    "packages": "package",
    "packaging": "package",
    "charges": "fee",
    "charge": "fee",
    "fees": "fee",
    "costs": "fee",
    "cost": "fee",
}

# Domain terms that indicate a claim is making a customer-support / policy promise
# rather than going off-topic (e.g. talking about the weather).
POLICY_DOMAIN_TERMS: Set[str] = {
    "refund", "return", "ship", "delivery", "courier", "pickup", "voucher",
    "credit", "coupon", "discount", "payout", "cash", "warranty", "exchange",
    "replacement", "hotline", "support", "policy", "fee", "free", "order",
    "item", "customer", "receipt", "package", "card", "compensation",
}
NUMBER_PATTERN = re.compile(
    r"(?P<currency>\$)?(?P<num>\d+(?:\.\d+)?)(?:\s*-\s*(?P<num_hi>\d+(?:\.\d+)?))?"
    r"(?:\s*(?P<unit>%|percent|days?|business\s+days?|hours?|weeks?|months?|years?))?",
    re.IGNORECASE,
)


class Verdict(str, Enum):
    SUPPORTED = "supported"
    PARTIAL = "partial"
    UNSUPPORTED = "unsupported"
    CONTRADICTED = "contradicted"
    OFF_TOPIC = "off_topic"


@dataclass
class ClaimResult:
    claim: str
    verdict: Verdict
    reason: str
    evidence: Optional[str] = None
    overlap_score: float = 0.0

    def to_dict(self) -> dict:
        data = asdict(self)
        data["verdict"] = self.verdict.value
        return data


@dataclass
class GroundReport:
    overall_verdict: Verdict
    claims: List[ClaimResult] = field(default_factory=list)
    missing_required_facts: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "overall_verdict": self.overall_verdict.value,
            "claims": [c.to_dict() for c in self.claims],
            "missing_required_facts": list(self.missing_required_facts),
        }


def split_sentences(text: str) -> List[str]:
    """Split text into non-empty sentences while preserving decimals like 5.5."""
    cleaned = re.sub(r"\s+", " ", text.strip())
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9$])", cleaned)
    return [p.strip() for p in parts if p.strip()]


def split_claims(answer: str) -> List[str]:
    """Split an AI answer into checkable claim units."""
    claims: List[str] = []
    for sentence in split_sentences(answer):
        # Break compound sentences joined by "; " or ", and " / ", but " / ", plus "
        subparts = re.split(
            r";\s+|,\s+(?:and|but|plus|however)\s+",
            sentence,
            flags=re.IGNORECASE,
        )
        for part in subparts:
            part = part.strip(" ,;")
            if part:
                claims.append(part)
    return claims


def _normalize_word(word: str) -> str:
    w = word.lower().strip(".,!?;:\"'()[]{}")
    if w in CANONICAL_MAP:
        return CANONICAL_MAP[w]
    if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
        singular = w[:-1]
        return CANONICAL_MAP.get(singular, singular)
    return w


def tokenize_content(text: str) -> Set[str]:
    """Extract normalized content words (excluding stopwords and pure punctuation)."""
    raw_words = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9'-]*", text.lower())
    tokens: Set[str] = set()
    for w in raw_words:
        norm = _normalize_word(w)
        if not norm or norm in STOPWORDS:
            continue
        # Preserve hyphenated negation terms like non-refundable AND their base
        tokens.add(norm)
    return tokens


def extract_numbers(text: str) -> List[Tuple[str, str]]:
    """Return list of (normalized_value, normalized_unit) tuples found in text."""
    results: List[Tuple[str, str]] = []
    for m in NUMBER_PATTERN.finditer(text):
        num = m.group("num")
        hi = m.group("num_hi")
        val = f"{num}-{hi}" if hi else num
        currency = m.group("currency") or ""
        unit_raw = (m.group("unit") or "").lower().strip()
        if unit_raw.startswith("business"):
            unit = "business_day"
        elif unit_raw.startswith("day"):
            unit = "day"
        elif unit_raw.startswith("hour"):
            unit = "hour"
        elif unit_raw.startswith("week"):
            unit = "week"
        elif unit_raw.startswith("month"):
            unit = "month"
        elif unit_raw.startswith("year"):
            unit = "year"
        elif unit_raw in ("%", "percent"):
            unit = "percent"
        elif currency == "$":
            unit = "usd"
        else:
            unit = ""
        results.append((val, unit))
    return results


def has_negation(text: str) -> bool:
    words = set(re.findall(r"[a-zA-Z0-9-]+", text.lower()))
    if words & NEGATION_TOKENS:
        return True
    return any(w.startswith("non-") or w.startswith("un") and w in ("unable", "unavailable") for w in words)


def _antonym_conflict(claim: str, ref_sentence: str) -> Optional[str]:
    claim_words = set(re.findall(r"[a-zA-Z0-9-]+", claim.lower()))
    ref_words = set(re.findall(r"[a-zA-Z0-9-]+", ref_sentence.lower()))
    for a, b in ANTONYM_PAIRS:
        if (a in claim_words and b in ref_words) or (b in claim_words and a in ref_words):
            return f"Opposite terms ('{a}' vs '{b}')"
    return None


def _number_conflict(
    claim_nums: List[Tuple[str, str]],
    ref_nums: List[Tuple[str, str]],
) -> Tuple[Optional[str], List[Tuple[str, str]]]:
    """Check if claim numbers conflict with reference numbers or are simply absent.

    Returns (conflict_reason_or_None, unmatched_claim_numbers).
    """
    unmatched: List[Tuple[str, str]] = []
    ref_by_unit = {}
    for val, unit in ref_nums:
        ref_by_unit.setdefault(unit, set()).add(val)

    for c_val, c_unit in claim_nums:
        if (c_val, c_unit) in ref_nums:
            continue
        # If reference has a different number for the same unit (e.g. 30 day vs 60 day)
        if c_unit and c_unit in ref_by_unit and c_val not in ref_by_unit[c_unit]:
            expected = ", ".join(sorted(ref_by_unit[c_unit]))
            return (
                f"Numeric mismatch for '{c_unit}': answer says {c_val}, reference says {expected}",
                unmatched,
            )
        # Also catch day vs business_day mismatch on same topic
        if c_unit in ("day", "business_day", "hour"):
            for alt_unit in ("day", "business_day", "hour"):
                if alt_unit in ref_by_unit:
                    expected = ", ".join(sorted(ref_by_unit[alt_unit]))
                    return (
                        f"Timeframe mismatch: answer says {c_val} {c_unit}, reference says {expected} {alt_unit}",
                        unmatched,
                    )
        unmatched.append((c_val, c_unit))
    return None, unmatched


def _score_sentence_overlap(claim_tokens: Set[str], ref_tokens: Set[str]) -> float:
    if not claim_tokens or not ref_tokens:
        return 0.0
    shared = claim_tokens & ref_tokens
    return len(shared) / len(claim_tokens)


def check_claim(claim: str, ref_sentences: Sequence[str], full_ref_tokens: Set[str]) -> ClaimResult:
    """Evaluate a single claim against the reference document sentences."""
    claim_tokens = tokenize_content(claim)
    if not claim_tokens:
        return ClaimResult(
            claim=claim,
            verdict=Verdict.OFF_TOPIC,
            reason="No checkable content terms found.",
        )

    # Check overall topical overlap against the entire reference doc first.
    doc_overlap = len(claim_tokens & full_ref_tokens) / len(claim_tokens)

    best_sentence = ""
    best_score = 0.0
    for sent in ref_sentences:
        score = _score_sentence_overlap(claim_tokens, tokenize_content(sent))
        if score > best_score:
            best_score = score
            best_sentence = sent

    if doc_overlap < 0.15 and best_score < 0.15:
        if claim_tokens & POLICY_DOMAIN_TERMS:
            return ClaimResult(
                claim=claim,
                verdict=Verdict.UNSUPPORTED,
                reason="Makes a support/policy claim not mentioned in the reference document.",
                evidence=None,
                overlap_score=round(doc_overlap, 2),
            )
        return ClaimResult(
            claim=claim,
            verdict=Verdict.OFF_TOPIC,
            reason="Claim shares almost no terms with the reference document.",
            evidence=None,
            overlap_score=round(doc_overlap, 2),
        )

    # Check for direct contradictions (antonym pairs, negation flips, or numeric mismatches).
    if best_sentence and best_score >= 0.25:
        antonym_issue = _antonym_conflict(claim, best_sentence)
        if antonym_issue:
            return ClaimResult(
                claim=claim,
                verdict=Verdict.CONTRADICTED,
                reason=f"Contradicts reference: {antonym_issue}.",
                evidence=best_sentence,
                overlap_score=round(best_score, 2),
            )

        claim_nums = extract_numbers(claim)
        ref_nums = extract_numbers(best_sentence)
        num_conflict, unmatched_nums = _number_conflict(claim_nums, ref_nums)
        if num_conflict:
            return ClaimResult(
                claim=claim,
                verdict=Verdict.CONTRADICTED,
                reason=num_conflict,
                evidence=best_sentence,
                overlap_score=round(best_score, 2),
            )

        if has_negation(claim) != has_negation(best_sentence) and best_score >= 0.35:
            return ClaimResult(
                claim=claim,
                verdict=Verdict.CONTRADICTED,
                reason="Polarity mismatch (negation in only one of claim or reference).",
                evidence=best_sentence,
                overlap_score=round(best_score, 2),
            )

        if unmatched_nums:
            missing_str = ", ".join(f"{v} {u}".strip() for v, u in unmatched_nums)
            return ClaimResult(
                claim=claim,
                verdict=Verdict.UNSUPPORTED,
                reason=f"Introduces numeric detail not in reference ({missing_str}).",
                evidence=best_sentence,
                overlap_score=round(best_score, 2),
            )

    # Check support strength.
    if best_score >= 0.55 or (doc_overlap >= 0.65 and best_score >= 0.40):
        # Make sure no ungrounded numbers exist across the entire reference either.
        claim_nums = extract_numbers(claim)
        all_ref_nums = [n for s in ref_sentences for n in extract_numbers(s)]
        _, unmatched_all = _number_conflict(claim_nums, all_ref_nums)
        if unmatched_all:
            missing_str = ", ".join(f"{v} {u}".strip() for v, u in unmatched_all)
            return ClaimResult(
                claim=claim,
                verdict=Verdict.UNSUPPORTED,
                reason=f"Adds ungrounded numeric detail ({missing_str}).",
                evidence=best_sentence,
                overlap_score=round(best_score, 2),
            )
        return ClaimResult(
            claim=claim,
            verdict=Verdict.SUPPORTED,
            reason="Supported by reference policy.",
            evidence=best_sentence,
            overlap_score=round(best_score, 2),
        )

    if best_score >= 0.30 or doc_overlap >= 0.35:
        return ClaimResult(
            claim=claim,
            verdict=Verdict.PARTIAL,
            reason="Partially overlaps reference, but includes unstated details.",
            evidence=best_sentence,
            overlap_score=round(best_score, 2),
        )

    return ClaimResult(
        claim=claim,
        verdict=Verdict.UNSUPPORTED,
        reason="Not backed by the reference document.",
        evidence=best_sentence or None,
        overlap_score=round(best_score, 2),
    )


def find_missing_required_facts(answer: str, required_facts: Iterable[str]) -> List[str]:
    """Flag required policy facts that the answer omitted."""
    answer_tokens = tokenize_content(answer)
    answer_nums = set(extract_numbers(answer))
    missing: List[str] = []

    for fact in required_facts:
        fact_tokens = tokenize_content(fact)
        if not fact_tokens:
            continue
        overlap = len(fact_tokens & answer_tokens) / len(fact_tokens)
        fact_nums = set(extract_numbers(fact))
        nums_covered = fact_nums.issubset(answer_nums) if fact_nums else True
        if overlap < 0.5 or not nums_covered:
            missing.append(fact)
    return missing


def _aggregate_verdict(claim_results: Sequence[ClaimResult], missing_facts: Sequence[str]) -> Verdict:
    if not claim_results:
        return Verdict.OFF_TOPIC
    verdicts = {c.verdict for c in claim_results}
    if Verdict.CONTRADICTED in verdicts:
        return Verdict.CONTRADICTED
    if verdicts == {Verdict.OFF_TOPIC}:
        return Verdict.OFF_TOPIC
    if verdicts == {Verdict.SUPPORTED} and not missing_facts:
        return Verdict.SUPPORTED
    if Verdict.SUPPORTED in verdicts or Verdict.PARTIAL in verdicts:
        return Verdict.PARTIAL
    return Verdict.UNSUPPORTED


def check_groundedness(
    reference: str,
    answer: str,
    required_facts: Optional[Sequence[str]] = None,
) -> GroundReport:
    """Check each claim in an AI answer against a reference policy document."""
    ref_sentences = split_sentences(reference)
    full_ref_tokens = tokenize_content(reference)
    claims = split_claims(answer)

    results = [check_claim(c, ref_sentences, full_ref_tokens) for c in claims]
    missing = find_missing_required_facts(answer, required_facts or [])
    overall = _aggregate_verdict(results, missing)

    return GroundReport(
        overall_verdict=overall,
        claims=results,
        missing_required_facts=missing,
    )
