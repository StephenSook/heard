"""Names illnesses that no Heard meeting covers, so a question about one gets honest silence instead of another illness's clip."""

from __future__ import annotations

import re

# Patterns that identify conditions covered by at least one archive meeting.
# Any match means the question names a covered condition; outside_condition
# returns None without checking OUTSIDE.
ARCHIVE_ALIASES: tuple[str, ...] = (
    r"\bwound",
    r"\bcovid",
    r"\balopecia",
    r"\balpha-?1\b",
    r"\baatd\b",
    r"\bautis",
    r"\basd\b",
    r"\bbreast cancer",
    r"\bchagas",
    r"\bchronic pain",
    r"\bsexual dysfunction",
    r"\bfibromyalgia",
    r"\bfunctional (gi|gastro)",
    r"\bibs\b",
    r"\birritable bowel",
    r"\bgastroparesis",
    r"\bdyspepsia",
    r"\bhemophilia",
    r"\bangioedema",
    r"\bhae\b",
    r"\bhiv\b",
    r"\bhuntington",
    r"\bpulmonary fibrosis",
    r"\bipf\b",
    r"\binborn error",
    r"\bpku\b",
    r"\bphenylketonuria",
    r"\blung cancer",
    r"\bnarcolep",
    r"\bneuropath",
    r"\bntm\b",
    r"\bmycobacter",
    r"\bparkinson",
    r"\btransplant",
    r"\bpsoria",
    r"\bpulmonary arterial hypertension",
    r"\bpah\b",
    r"\bsickle",
    r"\bscd\b",
    r"\bstimulant",
    r"\bmeth(amphetamine)?\b",
    r"\bcocaine",
    r"\bscleroderma",
    r"\bsystemic sclerosis",
    r"\bvitiligo",
    r"\bulcers?\b",
    r"\bsores?\b",
)

# Patterns that must be matched case-sensitively (on the original question text).
_CASE_SENSITIVE: frozenset[str] = frozenset({
    r"\bMS\b",
})

# (display_name, (pattern, ...)) pairs for conditions outside the archive.
# Patterns are matched case-insensitively on the lowercased+normalised question,
# except entries in _CASE_SENSITIVE which are matched on the original text.
OUTSIDE: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ALS", (r"\bals\b", r"\blou gehrig", r"\bamyotrophic lateral sclerosis")),
    ("multiple sclerosis", (r"\bmultiple sclerosis", r"\bMS\b")),
    ("diabetes", (r"\bdiabet",)),
    ("lupus", (r"\blupus\b",)),
    ("rheumatoid arthritis", (r"\brheumatoid arthritis",)),
    ("Crohn's disease", (r"\bcrohn'?s",)),
    ("ulcerative colitis", (r"\bulcerative colitis",)),
    ("cystic fibrosis", (r"\bcystic fibrosis",)),
    ("epilepsy", (r"\bepilep", r"\bseizure disorder")),
    ("migraine", (r"\bmigraine",)),
    ("asthma", (r"\basthma",)),
    ("COPD", (r"\bcopd\b",)),
    ("Alzheimer's disease", (r"\balzheimer", r"\bdementia\b")),
    ("muscular dystrophy", (r"\bmuscular dystrophy", r"\bduchenne")),
    ("myasthenia gravis", (r"\bmyasthenia gravis",)),
    ("endometriosis", (r"\bendometriosis",)),
    ("celiac disease", (r"\bceliac",)),
    ("heart failure", (r"\bheart failure",)),
    ("leukemia", (r"\bleukemia",)),
    ("lymphoma", (r"\blymphoma",)),
    ("melanoma", (r"\bmelanoma",)),
    ("prostate cancer", (r"\bprostate cancer",)),
    ("colon cancer", (r"\bcolo(n|rectal) cancer",)),
    ("ovarian cancer", (r"\bovarian cancer",)),
    ("pancreatic cancer", (r"\bpancreatic cancer",)),
    ("schizophrenia", (r"\bschizophreni",)),
    ("bipolar disorder", (r"\bbipolar",)),
    ("Ehlers-Danlos syndrome", (r"\behlers.?danlos",)),
    ("Lyme disease", (r"\blyme\b",)),
    ("cerebral palsy", (r"\bcerebral palsy",)),
    ("Down syndrome", (r"\bdown syndrome",)),
    ("Tourette syndrome", (r"\btourette",)),
)

OUTSIDE_MESSAGE = (
    "Heard has no FDA patient meeting about {name} yet."
    " Pick a meeting to hear people who live with other conditions."
)


def _normalise(question: str) -> str:
    """Lowercase and replace curly apostrophes with straight ones."""
    return question.lower().replace("\u2018", "'").replace("\u2019", "'")


def outside_condition(question: str) -> str | None:
    """Return the display name of the first OUTSIDE condition the question names.

    Returns None if any ARCHIVE_ALIASES pattern matches (the question already
    names a covered condition), or if no OUTSIDE pattern matches.
    """
    normalised = _normalise(question)

    for pattern in ARCHIVE_ALIASES:
        if re.search(pattern, normalised):
            return None

    for display_name, patterns in OUTSIDE:
        for pattern in patterns:
            if pattern in _CASE_SENSITIVE:
                if re.search(pattern, question):
                    return display_name
            else:
                if re.search(pattern, normalised):
                    return display_name

    return None
