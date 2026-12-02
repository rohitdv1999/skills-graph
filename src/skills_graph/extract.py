"""Skill extraction from free text (job descriptions, resumes).

Three steps:

1. Find every taxonomy term -- canonical names and aliases -- on word boundaries,
   normalising each hit to its canonical skill. Longer terms win overlaps, so
   "Google Cloud" is one skill and not "Google" plus "Cloud".
2. Decide negation per mention. A negation cue before the skill ("no Java
   required", "without Kubernetes", "do not need Go") or after it ("Java is not
   required") flips it, and the cue carries across a list ("no Java, Go or Rust")
   but not across a contrast ("no Java but strong Go").
3. Decide importance per mention: "nice to have", "preferred", "a plus" and
   friends, either inline or in a section heading, make a skill optional.

It is deliberately rule based: deterministic, explainable and free to run.
"""

from __future__ import annotations

import re

from .models import ExtractedSkill, Extraction, NegatedSkill, SkillRecord

_LEFT_BOUNDARY = r"(?<![A-Za-z0-9+#.])"
_RIGHT_BOUNDARY = r"(?![A-Za-z0-9+#]|\.[A-Za-z0-9])"

# sentence ends, semicolons and line breaks end a clause; so do contrast words
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|[;\n]+")
_CONTRAST = re.compile(r"\b(?:but|however|although|though|whereas|yet)\b", re.I)

_NEG_LEFT = re.compile(
    r"\b(?:no|not|without|never|neither|nor|excluding|except|avoid(?:ing)?)\b"
    r"|\b(?:do(?:es)?\s*n['’]?t|do(?:es)?\s+not|need\s+not|no\s+need\s+for)\s+"
    r"(?:need|require|want|expect|use|have|ask\s+for)\b",
    re.I,
)
# words that end a negation's reach: the sentence has moved on to something wanted
_NEG_BREAKERS = re.compile(
    r"\b(?:must|should|need|needs|require|requires|required|want|wants|looking|prefer|"
    r"preferred|plus|also|ideally|strong|proficient|proficiency|expert|expertise)\b",
    re.I,
)
_NEG_RIGHT = re.compile(
    r"\b(?:(?:is|are|was|will\s+be)\s+)?(?:not|never)\s+(?:be\s+)?"
    r"(?:required|needed|necessary|expected|essential|mandatory|a\s+requirement)\b"
    r"|\b(?:isn|aren)['’]?t\s+(?:required|needed|necessary|expected|essential|mandatory)\b",
    re.I,
)
_PREDICATE = re.compile(r"\b(?:is|are|was|were|will|be|has|have)\b", re.I)

_NICE_INLINE = re.compile(
    r"\b(?:nice[- ]to[- ]haves?|preferred|bonus|a\s+plus|desirable|good\s+to\s+have|"
    r"ideally|optional|an\s+advantage)\b",
    re.I,
)
_NICE_HEADING = re.compile(
    r"^\W*(?:nice[- ]to[- ]haves?|preferred(?:\s+(?:qualifications|skills))?|"
    r"bonus(?:\s+points)?|optional)\W*$",
    re.I,
)
_REQUIRED_HEADING = re.compile(
    r"^\W*(?:requirements?|required(?:\s+skills)?|must[- ]haves?|qualifications|"
    r"responsibilities|what\s+you(?:'|’)?ll\s+need)\W*$",
    re.I,
)


def _term_pattern(term: str) -> str:
    """Regex for a term, with spaces and hyphens interchangeable."""
    return r"[\s-]+".join(re.escape(part) for part in re.split(r"[\s-]+", term.strip()) if part)


class Extractor:
    def __init__(self, skills: list[SkillRecord]) -> None:
        folded: dict[str, str] = {}
        exact: dict[str, str] = {}
        for rec in skills:
            sensitive = set(rec.case_sensitive)
            for term in [rec.name, *rec.aliases]:
                if term in sensitive:
                    exact.setdefault(term, rec.name)
                else:
                    folded.setdefault(re.sub(r"[\s-]+", " ", term.lower()), rec.name)
        self._folded = folded
        self._exact = exact
        self._folded_re = self._compile(folded, re.I)
        self._exact_re = self._compile(exact, 0)

    @staticmethod
    def _compile(terms: dict[str, str], flags: int) -> re.Pattern[str] | None:
        if not terms:
            return None
        ordered = sorted(terms, key=len, reverse=True)
        body = "|".join(_term_pattern(t) for t in ordered)
        return re.compile(f"{_LEFT_BOUNDARY}(?:{body}){_RIGHT_BOUNDARY}", flags)

    # ------------------------------------------------------------------ finding

    def _mentions(self, text: str) -> list[tuple[int, int, str]]:
        found: list[tuple[int, int, str]] = []
        if self._folded_re:
            for m in self._folded_re.finditer(text):
                key = re.sub(r"[\s-]+", " ", m.group().lower())
                found.append((m.start(), m.end(), self._folded[key]))
        if self._exact_re:
            for m in self._exact_re.finditer(text):
                found.append((m.start(), m.end(), self._exact[re.sub(r"[\s-]+", " ", m.group())]))
        found.sort(key=lambda f: (-(f[1] - f[0]), f[0]))
        kept: list[tuple[int, int, str]] = []
        for start, end, skill in found:
            if all(end <= s or start >= e for s, e, _ in kept):
                kept.append((start, end, skill))
        return sorted(kept)

    # ------------------------------------------------------------------ context

    @staticmethod
    def _clause(text: str, start: int, end: int) -> tuple[int, int]:
        """Bounds of the clause holding text[start:end]."""
        lo, hi = 0, len(text)
        for m in _SENTENCE_BREAK.finditer(text):
            if m.end() <= start:
                lo = m.end()
            elif m.start() >= end:
                hi = m.start()
                break
        for m in _CONTRAST.finditer(text, lo, hi):
            if m.end() <= start:
                lo = m.end()
            elif m.start() >= end:
                hi = m.start()
                break
        return lo, hi

    @staticmethod
    def _is_negated(text: str, start: int, end: int, lo: int, hi: int) -> bool:
        left = text[lo:start]
        cue = None
        for cue in _NEG_LEFT.finditer(left):  # noqa: B007 - keep the last cue
            pass
        if cue is not None:
            gap = left[cue.end() :]
            if len(gap.split()) <= 8 and not _NEG_BREAKERS.search(gap):
                return True
        right = text[end:hi]
        m = _NEG_RIGHT.search(right)
        if m:
            gap = re.sub(
                r"\b(?:is|are|was|will\s+be)\s*$", "", right[: m.start()].rstrip(), flags=re.I
            )
            if (
                len(gap.split()) <= 8
                and not _PREDICATE.search(gap)
                and not _NEG_BREAKERS.search(gap)
            ):
                return True
        return False

    @staticmethod
    def _heading_modes(text: str) -> list[tuple[int, bool]]:
        """(line start offset, in a nice-to-have section) for every line."""
        modes: list[tuple[int, bool]] = []
        nice = False
        offset = 0
        for line in text.split("\n"):
            stripped = line.strip()
            if not stripped:
                nice = False
            elif _NICE_HEADING.match(stripped):
                nice = True
            elif _REQUIRED_HEADING.match(stripped):
                nice = False
            modes.append((offset, nice))
            offset += len(line) + 1
        return modes

    # ------------------------------------------------------------------ public

    def extract(self, text: str) -> Extraction:
        modes = self._heading_modes(text)

        def section_is_nice(pos: int) -> bool:
            current = False
            for off, nice in modes:
                if off > pos:
                    break
                current = nice
            return current

        positive: dict[str, dict] = {}
        negative: dict[str, list[str]] = {}
        for start, end, skill in self._mentions(text):
            lo, hi = self._clause(text, start, end)
            surface = text[start:end]
            if self._is_negated(text, start, end, lo, hi):
                negative.setdefault(skill, []).append(surface)
                continue
            nice = section_is_nice(start) or bool(_NICE_INLINE.search(text[lo:hi]))
            entry = positive.setdefault(skill, {"mentions": [], "required": False})
            entry["mentions"].append(surface)
            entry["required"] = entry["required"] or not nice

        return Extraction(
            skills=[
                ExtractedSkill(
                    skill=name,
                    mentions=v["mentions"],
                    importance="required" if v["required"] else "nice_to_have",
                )
                for name, v in positive.items()
            ],
            negated=[
                NegatedSkill(skill=name, mentions=m)
                for name, m in negative.items()
                if name not in positive
            ],
        )
