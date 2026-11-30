"""Skill extraction, evidence retrieval, and skill-gap analysis.

This module intentionally uses a transparent rule-based approach. It does not
infer that a candidate has a skill merely because a related skill is present.
Every detected skill is matched against an explicit alias and every evidence
snippet is copied from the supplied resume text.
"""

import re
from typing import Iterable


# Canonical skill names and commonly used written forms.
# Keep aliases specific: broad abbreviations can create false positives.
SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "python": ("python",),
    "java": ("java",),
    "c++": ("c++", "cpp"),
    "c#": ("c#", "c sharp"),
    ".net": (".net", "dotnet", "dot net"),
    "javascript": ("javascript", "java script"),
    "typescript": ("typescript", "type script"),
    "html": ("html",),
    "css": ("css",),
    "react": ("react", "react.js", "reactjs"),
    "angular": ("angular",),
    "vue.js": ("vue.js", "vuejs", "vue js"),
    "node.js": ("node.js", "nodejs", "node js"),
    "express.js": ("express.js", "expressjs", "express js"),
    "sql": ("sql",),
    "mysql": ("mysql",),
    "postgresql": ("postgresql", "postgres"),
    "mongodb": ("mongodb", "mongo db"),
    "pandas": ("pandas",),
    "numpy": ("numpy",),
    "scikit-learn": ("scikit-learn", "sklearn", "scikit learn"),
    "tensorflow": ("tensorflow",),
    "pytorch": ("pytorch", "torch"),
    "machine learning": ("machine learning", "machine-learning", "ml"),
    "deep learning": ("deep learning", "deep-learning"),
    "natural language processing": ("natural language processing", "nlp"),
    "sentence-transformers": ("sentence-transformers", "sentence transformers"),
    "data analysis": ("data analysis", "data analytics"),
    "power bi": ("power bi", "powerbi"),
    "tableau": ("tableau",),
    "excel": ("excel", "microsoft excel"),
    "aws": ("aws", "amazon web services"),
    "azure": ("azure", "microsoft azure"),
    "google cloud": ("google cloud", "gcp"),
    "docker": ("docker",),
    "kubernetes": ("kubernetes", "k8s"),
    "jenkins": ("jenkins",),
    "git": ("git",),
    "github": ("github",),
    "linux": ("linux",),
    "cybersecurity": ("cybersecurity", "cyber security"),
    "penetration testing": ("penetration testing",),
    "network security": ("network security",),
    "salesforce": ("salesforce",),
    "streamlit": ("streamlit",),
    "rest api": ("rest api", "restful api", "rest apis"),
    "fastapi": ("fastapi",),
    "flask": ("flask",),
    "django": ("django",),
    "agile": ("agile", "agile methodology"),
    "scrum": ("scrum",),
    "software testing": ("software testing", "software test"),
}

# Related indicators are used only when analysing a candidate resume.
# They are NOT added to the job-description skill list, so the required-skill
# denominator is not inflated. These relationships are useful signals, not
# proof of equivalent depth: GitHub is Git-related, and MySQL uses SQL.
RELATED_SKILL_INDICATORS: dict[str, tuple[str, ...]] = {
    "git": ("github",),
    "sql": ("mysql",),
}


# Phrases that often indicate practical work rather than a bare keyword list.
_ACTION_TERMS = re.compile(
    r"\b(developed|built|created|implemented|designed|deployed|integrated|"
    r"trained|analyzed|automated|maintained|tested|optimized|used|worked|"
    r"engineered|programmed|constructed|delivered|managed)\b",
    re.IGNORECASE,
)


def _normalize_text(text: str) -> str:
    """Normalize text while retaining punctuation needed by skill aliases."""
    if not isinstance(text, str):
        raise TypeError("Input text must be a string.")
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _contains_skill(text: str, aliases: Iterable[str]) -> bool:
    """Match a complete alias, avoiding accidental partial-word matches."""
    for alias in aliases:
        escaped_alias = re.escape(alias.lower())
        # Lookarounds handle punctuation-based names such as C++, C# and .NET.
        pattern = rf"(?<![a-z0-9]){escaped_alias}(?![a-z0-9])"
        if re.search(pattern, text, flags=re.IGNORECASE):
            return True
    return False


def extract_skills(text: str) -> set[str]:
    """Return the set of canonical skills explicitly mentioned in text."""
    normalized_text = _normalize_text(text)
    return {
        skill
        for skill, aliases in SKILL_ALIASES.items()
        if _contains_skill(normalized_text, aliases)
    }


def _split_into_evidence_units(text: str) -> list[str]:
    """Split PDF-extracted text into readable, source-faithful snippets."""
    units: list[str] = []

    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip(" \t•▪◦-–—")
        if not line:
            continue

        # A PDF parser may return an entire paragraph on one line. Split at
        # sentence boundaries, but do not alter or generate the source wording.
        pieces = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"'])", line)
        for piece in pieces:
            snippet = piece.strip(" \t•▪◦-–—")
            if snippet:
                units.append(snippet)

    # Preserve order while removing duplicate snippets (case-insensitively).
    unique_units: list[str] = []
    seen: set[str] = set()
    for unit in units:
        key = _normalize_text(unit)
        if key and key not in seen:
            seen.add(key)
            unique_units.append(unit)
    return unique_units


def _evidence_quality(snippet: str) -> tuple[int, int, int]:
    """Prioritize practical descriptions over short skills-list fragments."""
    has_action = bool(_ACTION_TERMS.search(snippet))
    useful_length = 1 if 45 <= len(snippet) <= 280 else 0
    # Prefer concise evidence, while keeping action-led project descriptions first.
    return (int(has_action), useful_length, min(len(snippet), 280))


def extract_skill_evidence(text: str) -> dict[str, list[str]]:
    """Map each detected skill to up to four original supporting snippets.

    Snippets are taken directly from the resume. Action-led project/experience
    statements are ranked before short keyword-list entries where available.
    """
    if not isinstance(text, str):
        raise TypeError("Input text must be a string.")

    evidence: dict[str, list[str]] = {}
    evidence_units = _split_into_evidence_units(text)

    for skill, aliases in SKILL_ALIASES.items():
        matching_units = [
            unit
            for unit in evidence_units
            if _contains_skill(_normalize_text(unit), aliases)
        ]
        if matching_units:
            # Stable sorting keeps original document order when quality ties.
            matching_units.sort(key=_evidence_quality, reverse=True)
            evidence[skill] = matching_units[:4]

    return evidence


def analyze_skill_gap(
    candidate_text: str,
    job_description: str,
) -> dict[str, object]:
    """Compare explicitly detected candidate skills with required JD skills.

    Skill coverage is the percentage of distinct recognized JD skills that
    also appear in the resume. It is not a hiring probability or a measure of
    overall candidate quality.
    """
    if not isinstance(candidate_text, str) or not isinstance(job_description, str):
        raise TypeError("Candidate text and job description must be strings.")

    candidate_skills = extract_skills(candidate_text)
    required_skills = extract_skills(job_description)
    candidate_evidence = extract_skill_evidence(candidate_text)

    # Add narrowly defined candidate-side indicators. For example, a resume
    # mentioning GitHub can provide a Git-related signal, and MySQL can provide
    # an SQL-related signal. Keep the original wording as the evidence and do
    # not add these indicators to required_skills from the job description.
    for related_skill, indicator_skills in RELATED_SKILL_INDICATORS.items():
        if any(indicator in candidate_skills for indicator in indicator_skills):
            candidate_skills.add(related_skill)
            if related_skill not in candidate_evidence:
                candidate_evidence[related_skill] = [
                    snippet
                    for indicator in indicator_skills
                    for snippet in candidate_evidence.get(indicator, [])
                ][:4]

    matched_skills = candidate_skills & required_skills
    missing_skills = required_skills - candidate_skills
    additional_skills = candidate_skills - required_skills

    match_percentage = (
        round(len(matched_skills) / len(required_skills) * 100, 2)
        if required_skills
        else 0.0
    )

    matched_skill_evidence = {
        skill: candidate_evidence.get(skill, [])
        for skill in sorted(matched_skills)
    }

    return {
        "candidate_skills": sorted(candidate_skills),
        "required_skills": sorted(required_skills),
        "matched_skills": sorted(matched_skills),
        "missing_skills": sorted(missing_skills),
        "additional_skills": sorted(additional_skills),
        "match_percentage": match_percentage,
        "matched_skill_evidence": matched_skill_evidence,
    }
