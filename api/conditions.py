"""Names illnesses that no Heard meeting covers, so a question about one gets honest silence instead of another illness's clip."""

from __future__ import annotations

import re
from collections.abc import Collection

# (meeting_id, display_name, (pattern, ...)) for every archive meeting.
# Matched case-insensitively on the normalised question.
ARCHIVE: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("C01", "chronic wounds",                    (r"\bwound", r"\bulcers?\b", r"\bsores?\b")),
    ("C02", "Long COVID",                         (r"\bcovid",)),
    ("C03", "alopecia areata",                    (r"\balopecia",)),
    ("C04", "alpha-1 antitrypsin deficiency",     (r"\balpha ?1\b", r"\bantitrypsin\b", r"\baatd\b")),
    ("C05", "autism",                             (r"\bautis", r"\basd\b")),
    ("C06", "breast cancer",                      (r"\bbreast cancer",)),
    ("C07", "Chagas disease",                     (r"\bchagas",)),
    ("C08", "chronic pain",                       (r"\bchronic pain",)),
    ("C09", "female sexual dysfunction",          (r"\bsexual dysfunction",)),
    ("C10", "fibromyalgia",                       (r"\bfibromyalgia",)),
    ("C11", "functional GI disorders",            (r"\bfunctional (gi|gastro)", r"\bibs\b", r"\birritable bowel", r"\bgastroparesis", r"\bdyspepsia")),
    ("C12", "hemophilia",                         (r"\bhaem?ophilia",)),
    ("C13", "hereditary angioedema",              (r"\bangioedema", r"\bhae\b")),
    ("C14", "HIV",                                (r"\bhiv\b",)),
    ("C15", "Huntington's disease",               (r"\bhuntington",)),
    ("C16", "pulmonary fibrosis",                 (r"\bpulmonary fibrosis", r"\bipf\b")),
    ("C17", "inborn errors of metabolism",        (r"\binborn error", r"\bpku\b", r"\bphenylketonuria")),
    ("C18", "lung cancer",                        (r"\blung cancer",)),
    ("C19", "narcolepsy",                         (r"\bnarcolep",)),
    ("C20", "neuropathic pain",                   (r"\bneuropath",)),
    ("C21", "NTM lung infections",                (r"\bntm\b", r"\bmycobacter")),
    ("C22", "Parkinson's disease",                (r"\bparkinson",)),
    ("C23", "organ transplant",                   (r"\btransplant",)),
    ("C24", "psoriasis",                          (r"\bpsoria",)),
    ("C25", "pulmonary arterial hypertension",    (r"\bpulmonary arterial hypertension", r"\bpah\b")),
    ("C26", "sickle cell disease",                (r"\bsickle", r"\bscd\b")),
    ("C27", "stimulant use disorder",             (r"\bstimulant", r"\bmeth(amphetamine)?\b", r"\bcocaine")),
    ("C28", "systemic sclerosis",                 (r"\bscleroderma", r"\bsystemic sclerosis")),
    ("C29", "vitiligo",                           (r"\bvitiligo",)),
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

UNINDEXED_MESSAGE = (
    "Heard can't play the FDA meeting about {name} yet."
    " Pick a meeting to hear people who live with other conditions."
)


def _normalise(question: str) -> str:
    """Lowercase, replace curly apostrophes with straight ones, and hyphens with spaces."""
    return question.lower().replace("\u2018", "'").replace("\u2019", "'").replace("-", " ")


def outside_condition(question: str, indexed: Collection[str]) -> str | None:
    """Return a silent message if the question names a condition not in the indexed set.

    Decision order:
    (a) Any ARCHIVE entry whose meeting_id is in indexed matches -> return None.
    (b) Any ARCHIVE entry matches but its meeting is not indexed -> return
        UNINDEXED_MESSAGE naming the first such entry.
    (c) Any OUTSIDE entry matches -> return OUTSIDE_MESSAGE naming it.
    (d) None.
    """
    normalised = _normalise(question)

    unindexed_name: str | None = None

    for meeting_id, display_name, patterns in ARCHIVE:
        matched = any(re.search(p, normalised) for p in patterns)
        if not matched:
            continue
        if meeting_id in indexed:
            return None
        if unindexed_name is None:
            unindexed_name = display_name

    if unindexed_name is not None:
        return UNINDEXED_MESSAGE.format(name=unindexed_name)

    for display_name, patterns in OUTSIDE:
        for pattern in patterns:
            if pattern in _CASE_SENSITIVE:
                if re.search(pattern, question):
                    return OUTSIDE_MESSAGE.format(name=display_name)
            else:
                if re.search(pattern, normalised):
                    return OUTSIDE_MESSAGE.format(name=display_name)

    return None
