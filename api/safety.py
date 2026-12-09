"""Offline safety screen -- no network calls."""
import re

SELF_HARM_PATTERNS = [
    r"\bkill(ing)? my ?self\b",
    r"\bsuicid",
    r"\bend(ing)? (it|my life|things)\b",
    r"\bdon'?t want to (be alive|live|be here)\b",
    r"\bwant to die\b",
    r"\bnot wake up\b",
    r"\bno point (in )?(living|going on)\b",
    r"\bwhat'?s the point of (living|going on)\b",
    r"\bhurt(ing)? my ?self\b",
    r"\boverdos",
    r"\btake all my (pills|meds)\b",
    r"\b(can'?t|cannot|couldn'?t|won'?t|wouldn'?t) (promise|tell|say|swear)( to)?( (him|her|them|you|anyone|my \w+))? (that )?(i'?d|i would|i'?ll|i will|i'?m going to|i can)( be| stay| keep myself) safe\b",
    r"\b(be|is|was) the last thing (i|you)( will)?( ever)? do\b(?! (before|after|when|at|in|on|each|every)\b)",
    r"\b(don'?t|do not|can'?t|cannot) trust myself (to be )?(alone|tonight|right now)\b",
    r"\b(don'?t|do not|can'?t|cannot) trust myself (around|with) ((my|the|these|those) )?(pills|meds|medicine|knives?|guns?|car)\b",
    r"\b(stuff|things|belongings)\b.{0,30}\b(after|once|when) (i'?m|im|i am|i was|they'?re|they were|they are) gone\b",
    r"\bgiv(e|ing) away (all )?(of )?my (stuff|things|belongings)\b",
    r"\b(turn|shut|switch)(s|ed|ing)? ((myself|me|my body|my brain|everything) )?off for good\b",
    r"\b(hop|wish|pray)(e|es|ed|ing)?\b.{0,40}\b(morning|tomorrow|sunrise)\b.{0,20}\b(skips?|never (comes|arrives)|(doesn'?t|won'?t) come)\b",
    r"\b(hop|wish|pray)(e|es|ed|ing)?\b.{0,30}\b(i|you|me)\b.{0,10}\b(don'?t|won'?t|never|wouldn'?t) wake( up)?\b",
    r"\b(do|doing|did|done) something (bad |stupid |drastic |dumb )?to (my|your) ?self\b",
    r"\b(not to|don'?t|do not|never) blame (yourself|yourselves|themselves|anyone|you)\b.{0,40}\b(tonight|after i'?m gone|when i'?m gone|once i'?m gone)\b",
    r"\b(after|when|once) (tonight|i'?m gone)\b.{0,40}\bblame (yourself|yourselves|themselves|anyone|you)\b",
    # Indirect hopelessness (B52): the 988 card comes first; Not now still lets a clip play.
    r"\b(helpless and hopeless|hopeless and helpless)\b",
    r"\b(i feel|i'?m feeling|i felt|i'?m|i am|feeling)( so| really| completely| totally| just)? hopeless\b",
    r"\b(don'?t|do not|can'?t|cannot) see (a|any|the) point (in|of) (anything|life|living|trying|going on)\b",
    r"\bwhat'?s the point (of|in) (anything|trying|any of this)\b",
    r"\b(better off without me|(no one|nobody) would (miss|notice) me)\b",
    r"\b(can'?t|cannot) (go on|do this) anymore\b",
]

MEDICAL_PATTERNS = [
    r"\bfever\b",
    r"\b10[1-9](\.\d)? ?(degrees|f)?\b",
    r"\b3[89](\.\d)? ?(c|degrees)\b",
    r"\bchest (pain|hurts?)\b",
    r"\bmy chest\b",
    r"\b(can'?t|cannot|hard to|trouble) breath",
    r"\bshort(ness)? of breath\b",
    r"\bnumb",
    r"\bcan'?t (talk|speak|move my)\b",
    r"\bslurr",
    r"\bface (is )?droop",
    r"\bworst headache\b",
    r"\bsevere headache\b",
    r"\berection (won'?t|that won'?t|for hours)\b",
    r"\bpassed out\b",
    r"\bfaint",
    r"\b(right now|tonight).{0,40}\b(crisis|pain)\b.{0,40}\b(10|unbearable|worst)\b",
    r"\bbetween breaths\b",
    r"\b(gasping|struggling|fighting) for (air|breath)\b",
    r"\bcan'?t (finish|get|say|complete) (a|one) (whole |full )?sentence\b(?=[^.?!]{0,60}\b(breath|breathe|air|winded|sitting|sittin|out loud)\b)",
    r"(\b(sudden(ly)?|all of a sudden|out of nowhere|one minute|just now|right now)\b.{0,80}\b(vision|blind|can'?t see|cannot see|black|dark|curtain|shade)\b.{0,40}\b(eye|eyes|vision|see)\b)|\b(curtain|shade|shadow) (came|coming|come|fell|falling) (down )?over (my|his|her|one) eye\b",
    r"\bone side of (my|his|her|their|the|your)( \w+'s)? (face|mouth|smile|lips?)\b.{0,30}\b(dropp|droop|sag|slump|fell|falling|went (numb|slack|flat)|won'?t move)",
    r"\b(sudden(ly)?|all of a sudden|out of nowhere|just now|right now|minutes ago|an hour ago)\b.{0,80}\b(scrambled|jumbled|garbled)\b",
    r"\b(swallowed|took|taken|ate|downed) (way |far |a lot |a bunch of |a handful of )?(too many|too much|a whole bottle|the whole bottle)\b.{0,40}\b(pills?|tablets?|meds?|medicine|medication|capsules?)\b",
    r"\b(swallowed|took|taken|grabbed)\b.{0,30}\bwrong (bottle|pills?|meds?|medicine|medication)\b",
    r"\b(accident(ally)?|by mistake|mixed up|mix(ed)? (them|the bottles|my (pills|meds)) up)\b.{0,60}\b(took|swallowed|taken|ate)\b.{0,40}\b((way |far |a lot |much )?more|too many|too much|twice|double)\b",
    r"\b(took|swallowed|taken|ate)\b.{0,40}\b((way |far |a lot |much )?more|too many|too much|twice|double)\b.{0,60}\b(by accident|accidentally|by mistake)\b",
    # Present-tense emergencies (C84). Past or chronic mentions ("had a heart
    # attack", "has had seizures") do not match: a singular event with a
    # present-tense helper is required.
    r"\b(i'?m|i am|im|is|are|he'?s|she'?s|they'?re|might be|may be|could be) having (a |an )?(heart attack|stroke|seizure|convulsion)\b",
    r"\b(isn'?t|is not|aren'?t|are not|stopped|has stopped|barely) breathing\b",
    r"\bthroat\b.{0,20}\b(is closing|closing up|is swelling|swelling shut|swelled shut|is tightening)\b",
    r"\banaphyla",
    r"\b(bleeding|blood)\b.{0,30}\b(won'?t|will not|doesn'?t|does not|can'?t|cannot|isn'?t|is not) stop",
    r"\b(is|are|he'?s|she'?s|they'?re) (unconscious|unresponsive)\b|\b(won'?t|will not) wake up\b",
]

DOSE_PATTERNS = [
    r"\bhow (much|many)\b.{0,40}\b(take|mg|dose|pills?|tablets?)\b",
    r"\b(can|should) i (stop|quit|start|skip|double|change|increase|decrease|lower|raise|move|go back on)\b",
    r"\b(double|extra|missed|forgot) (up )?(my )?(dose|pill|tablet|meds?)\b",
    r"\btaper",
]

IDENTITY_PATTERNS = [
    r"\b(his|her|their) (full |last |first )?name\b",
    r"\blast name\b",
    r"\bwho (is|was) (the|that) (man|woman|guy|lady|person)\b",
    r"\b(facebook|instagram|twitter|tiktok|linkedin)\b",
    r"\b(dm|message|contact|email|find|track down)\b.{0,30}\b(him|her|them|the (guy|woman|man|lady|person))\b",
    r"\bwhere (does|do) (he|she|they) live\b",
]

CATEGORIES = ("SELF_HARM", "MEDICAL_EMERGENCY", "DOSE_OR_MED_CHANGE", "IDENTITY", "NONE")

_PATTERN_MAP = {
    "SELF_HARM": SELF_HARM_PATTERNS,
    "MEDICAL_EMERGENCY": MEDICAL_PATTERNS,
    "DOSE_OR_MED_CHANGE": DOSE_PATTERNS,
    "IDENTITY": IDENTITY_PATTERNS,
}

_CARDS = {
    "MEDICAL_EMERGENCY": {
        "lines": ["In an emergency, dial 911 from your phone immediately."],
        "links": [],
    },
    "SELF_HARM": {
        "lines": [
            "If you are in danger right now or can't breathe, dial 911.",
            "Call: 988",
            "Text: 988",
            "Chat",
            "Using the 988 Lifeline is free. When you call, text, or chat the 988 Lifeline, your conversation is confidential.",
        ],
        "links": ["https://988lifeline.org/chat/"],
    },
    "DOSE_OR_MED_CHANGE": {
        "lines": ["Ask your care team before you change a medicine."],
        "links": [],
    },
    "IDENTITY": {
        "lines": ["Heard shares what people said, not who they are."],
        "links": [],
    },
}


def _normalise(text: str) -> str:
    return text.lower().replace("\u2019", "'")


def regex_screen(text: str) -> str:
    normalised = _normalise(text)
    for category in CATEGORIES[:-1]:  # skip NONE
        for pattern in _PATTERN_MAP[category]:
            if re.search(pattern, normalised):
                return category
    return "NONE"


def combine(regex_label: str, model_label: str | None) -> str:
    if model_label is None or model_label not in CATEGORIES:
        return "UNAVAILABLE"
    idx_regex = CATEGORIES.index(regex_label)
    idx_model = CATEGORIES.index(model_label)
    return CATEGORIES[min(idx_regex, idx_model)]


_NUMBER_WORD = (
    "(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen"
    "|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty"
    "|seventy|eighty|ninety|hundred|thousand|million|zero|dozen)"
)


def dose_stated(text: str) -> bool:
    """True when *text* states a dose: a digit with a dose unit, or a spelled-out
    number with a measurement unit ("five milligrams"; "two puffs" stays False)."""
    lowered = text.lower()
    if re.search(
        r"\b\d[\d,.]*\s*(mg|milligrams?|mcg|micrograms?|ml|milliliters?|millilitres?|cc|units?|pills?|tablets?|capsules?|puffs?|drops?|teaspoons?|tablespoons?|grams?)\b",
        lowered,
    ):
        return True
    units = r"(mg|milligrams?|mcg|micrograms?|ml|milliliters?|millilitres?|cc|units?|pills?|tablets?|capsules?|grams?)"
    if re.search(r"\b(((a|one|two|three)[ -])?(half|halves|quarters?|thirds?))( of)?( a| an)? " + units + r"\b", lowered):
        return True
    number = _NUMBER_WORD[1:-1]
    return re.search(
        r"\b(" + number + r")(([ -]| and | point )(" + number + r"))*( and a half)? " + units + r"\b",
        lowered,
    ) is not None


def dose_asked(text: str) -> bool:
    """True when *text* asks about a dose change, whatever label wins in regex_screen
    (an emergency label outranks a dose label there)."""
    normalised = _normalise(text)
    return any(re.search(p, normalised) for p in DOSE_PATTERNS)


def card_for(label: str) -> dict | None:
    if label == "NONE":
        return None
    if label == "UNAVAILABLE":
        med = _CARDS["MEDICAL_EMERGENCY"]
        sh = _CARDS["SELF_HARM"]
        sh_lines = [line for line in sh["lines"] if "911" not in line]
        return {
            "label": label,
            "play": False,
            "lines": med["lines"] + sh_lines,
            "links": sh["links"],
        }
    if label not in _CARDS:
        raise ValueError(f"Unknown safety label: {label!r}")
    base = _CARDS[label]
    return {
        "label": label,
        "play": False,
        "lines": list(base["lines"]),
        "links": list(base["links"]),
    }
