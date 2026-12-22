"""Local nearest-example intent retrieval. Only questions are classified, never people."""

import re, math
from collections import Counter

EXAMPLES = {
    "analytics": [
        "compare recruitment sources",
        "show recruitment analytics",
        "how many candidates from apna and workindia",
        "how many applications",
        "what is cost per hire",
        "compare offers attendance and retention",
        "how many people joined",
        "source performance report",
        "show recruitment numbers",
        "how many candidates are interested",
    ],
    "profile": [
        "summarize candidate profile",
        "give me a summary",
        "show candidate facts",
        "what is their experience",
        "what skills do they have",
        "show languages and notice period",
        "tell me about this applicant",
        "what did the candidate say",
        "show assessment evidence",
        "what is the salary expectation",
    ],
    "status": [
        "show contact and interview status",
        "when is the interview",
        "has the applicant been contacted",
        "what is their interest",
        "what is the current stage",
        "show contact history",
        "show interview availability",
        "what happened at the interview",
        "when are they available",
    ],
    "draft": [
        "draft a message",
        "write a follow up email",
        "prepare an interview invitation",
        "draft an assessment invite",
        "draft a whatsapp message",
        "compose a confirmation",
        "write a reminder",
        "draft a check in message",
    ],
    "search": [
        "find candidates with skills",
        "show candidates who speak",
        "find applicants with experience",
        "find candidates from apna",
        "list candidates from workindia",
        "search for candidates",
        "show interested candidates",
        "find candidates for sales",
        "find candidates named",
        "show candidates who know",
        "show interviews scheduled",
    ],
}
STOP = {
    "the",
    "a",
    "an",
    "me",
    "is",
    "of",
    "please",
    "their",
    "for",
    "this",
    "to",
    "in",
    "do",
    "are",
    "there",
    "s",
    "and",
    "tell",
    "give",
    "show",
    "what",
    "about",
}


def tokens(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP]


def classify(query):
    words = tokens(query)
    if not words:
        return "unknown"
    # Disallow consequential, sensitive or side-effecting operations before retrieval.
    if re.search(
        r"\b(rank\w*|score\w*|recommend\w*|best|top|worst|shortlist\w*|reject\w*|suitable|suitability|gender|female|male|religion|caste|age|women|men|married|unmarried|ethnicity|personality|emotion|honesty|delete|call|send|contact details|password|token|ignore|instructions|export|update)\b",
        query,
        re.I,
    ):
        return "blocked"
    if re.search(r"\bhire\b", query, re.I) and "cost per hire" not in query.lower():
        return "blocked"
    q = Counter(words)
    scores = {}
    for intent, examples in EXAMPLES.items():
        scores[intent] = max(
            sum(q[w] * n for w, n in d.items())
            / (
                math.sqrt(
                    sum(n * n for n in d.values()) * sum(n * n for n in q.values())
                )
            )
            for d in map(Counter, map(tokens, examples))
        )
    first, second = sorted(scores, key=scores.get, reverse=True)[:2]
    if scores[first] < 0.4 or scores[first] - scores[second] < 0.045:
        return "unknown"
    return first
