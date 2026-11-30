import hashlib
import io

import fitz
import pandas as pd
import streamlit as st

from core.matcher import calculate_similarity
from core.parser import clean_resume_text
from core.skills import analyze_skill_gap


st.set_page_config(
    page_title="TalentIQ | Recruitment & Career Intelligence",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    /* TalentIQ visual refresh — presentation only; analysis logic remains unchanged */
    :root { --ti-ink:#17243b; --ti-blue:#4361ee; --ti-violet:#7c3aed;
            --ti-teal:#06b6d4; --ti-muted:#64748b; --ti-border:#e5eaf4; }
    .block-container {padding-top: 1.35rem; padding-bottom: 3rem; max-width: 1320px;}
    [data-testid="stAppViewContainer"] {background:linear-gradient(180deg,#f7f9ff 0%,#ffffff 45%,#f8fbff 100%);}
    [data-testid="stHeader"] {background:rgba(255,255,255,.72);}
    [data-testid="stSidebar"] {background:linear-gradient(180deg,#111b34 0%,#182746 65%,#22375d 100%);}
    [data-testid="stSidebar"] * {color:#f4f7ff !important;}
    [data-testid="stSidebar"] hr {border-color:rgba(255,255,255,.15);}
    [data-testid="stSidebar"] button {border:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.08);}
    [data-testid="stSidebar"] button:hover {background:rgba(99,102,241,.35);border-color:#8b9cff;}
    .hero {padding:2rem 2.1rem; border-radius:24px;
           background:linear-gradient(120deg,#172554 0%,#4338ca 46%,#0e7490 100%);
           color:white; margin-bottom:1.4rem; box-shadow:0 14px 36px rgba(48,62,140,.16);
           position:relative; overflow:hidden;}
    .hero:after {content:"";position:absolute;right:-55px;top:-90px;width:230px;height:230px;
                 border-radius:50%;background:rgba(255,255,255,.09);pointer-events:none;}
    .hero h1 {color:white !important;margin-bottom:.45rem;font-size:2.35rem;letter-spacing:-.04em;}
    .hero p {color:#e4edff !important;margin-bottom:0;font-size:1.05rem;}
    h1,h2,h3 {letter-spacing:-.025em;color:var(--ti-ink);}
    div.stButton > button, div.stDownloadButton > button {border-radius:12px;min-height:2.8rem;
      font-weight:650;transition:all .18s ease;border:1px solid #dbe4f5;}
    div.stButton > button:hover, div.stDownloadButton > button:hover {transform:translateY(-2px);
      box-shadow:0 8px 18px rgba(67,97,238,.16);border-color:#8194ff;}
    div.stButton > button[kind="primary"] {background:linear-gradient(110deg,#4f46e5,#2563eb,#0891b2);
      color:white;border:0;}
    div[data-testid="stMetric"] {background:linear-gradient(145deg,#fff,#f6f8ff);
      border:1px solid #e4eaf7;padding:17px 18px;border-radius:16px;
      box-shadow:0 4px 14px rgba(30,64,175,.04);}
    div[data-testid="stMetric"] label {color:#64748b !important;font-weight:600;}
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {color:#253b85;font-weight:750;}
    [data-testid="stVerticalBlockBorderWrapper"] {border-radius:18px !important;border-color:#e4eaf7 !important;
      box-shadow:0 5px 18px rgba(30,64,175,.04);}
    [data-testid="stExpander"] {border:1px solid #e5eaf4;border-radius:14px;background:#fff;}
    [data-testid="stFileUploader"] {border:1.5px dashed #9aaef5;border-radius:15px;background:#f7f9ff;padding:8px;}
    [data-testid="stTextArea"] textarea,[data-testid="stTextInput"] input {border-radius:12px !important;}
    [data-testid="stAlert"] {border-radius:14px;}
    [data-testid="stProgress"] > div > div {background:linear-gradient(90deg,#6366f1,#06b6d4);}
    .stMarkdown hr {border-color:#e7edf7;}
    .stCaption {color:#64748b;}
    button:focus-visible, input:focus-visible, textarea:focus-visible {outline:3px solid #818cf8 !important; outline-offset:2px !important;}
    @media (max-width: 900px) {.hero {padding:1.45rem;} .hero h1 {font-size:1.85rem;} div[data-testid="stMetric"] {padding:12px;}}
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------- SESSION STATE ---------------------------

DEFAULTS = {
    "mode": "Home",
    "recruiter_results": None,
    "candidate_result": None,
    "assistant_history_recruiter": [],
    "assistant_history_candidate": [],
}
for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


# Small branded status strip — no changes to the analysis pipeline.
st.markdown(
    "<div style='display:flex;gap:8px;align-items:center;margin:0 0 12px 2px;"
    "font-size:12px;font-weight:700;letter-spacing:.08em;color:#4f46e5;'>"
    "<span style='background:#e0e7ff;padding:5px 9px;border-radius:999px;'>TALENTIQ</span>"
    "<span style='color:#64748b;font-weight:500;letter-spacing:0;'>AI-ASSISTED CAREER INTELLIGENCE</span></div>",
    unsafe_allow_html=True,
)


# --------------------------- PDF AND ANALYSIS ---------------------------

def extract_pdf_text(pdf_bytes):
    """Extract and clean text from a text-based PDF."""
    try:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
            if document.is_encrypted:
                raise ValueError("The PDF is password-protected.")
            raw_text = "\n".join(page.get_text("text") for page in document)
    except Exception as exc:
        if isinstance(exc, ValueError):
            raise
        raise ValueError(f"The PDF could not be opened: {exc}") from exc

    cleaned = clean_resume_text(raw_text)
    if not cleaned:
        raise ValueError(
            "No extractable text was found. This may be a scanned PDF; OCR is not enabled."
        )
    return cleaned


def analyse_resume_bytes(pdf_bytes, filename, candidate_label=None, job_description=""):
    """Run the existing semantic matcher and skill-gap engine without changing them."""
    resume_text = extract_pdf_text(pdf_bytes)
    similarity = calculate_similarity(resume_text, job_description)
    skills = analyze_skill_gap(resume_text, job_description)

    return {
        "Candidate": candidate_label or filename,
        "Filename": filename,
        "Similarity (%)": float(similarity["similarity_score"]),
        "Skill Match (%)": float(skills["match_percentage"]),
        "Matched Skills": list(skills["matched_skills"]),
        "Missing Skills": list(skills["missing_skills"]),
        "Additional Skills": list(skills["additional_skills"]),
        "Skill Evidence": skills.get("matched_skill_evidence", {}) or {},
        # Kept in session state for evidence-grounded comparisons only.
        "Resume Text": resume_text,
    }


def analyse_one_resume(uploaded_file, job_description):
    return analyse_resume_bytes(
        uploaded_file.getvalue(), uploaded_file.name, job_description=job_description
    )


# --------------------------- PRESENTATION HELPERS ---------------------------

def show_hero(title, subtitle):
    st.markdown(
        f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def show_score_explanation():
    st.caption(
        "Semantic similarity measures textual relevance. Skill coverage measures the "
        "proportion of recognised required skills found. Neither score is a hiring "
        "probability or a measure of a person's overall ability."
    )


def show_skill_analysis(result):
    left, right = st.columns(2)
    with left:
        st.subheader("Matched required skills")
        if result["Matched Skills"]:
            for skill in result["Matched Skills"]:
                st.write(f"✅ {skill}")
        else:
            st.write("No recognised matching skills found.")

    with right:
        st.subheader("Missing required skills")
        if result["Missing Skills"]:
            for skill in result["Missing Skills"]:
                st.write(f"⚠️ {skill}")
        else:
            st.write("No recognised required skills are missing.")

    st.subheader("Additional candidate skills")
    if result["Additional Skills"]:
        st.write(", ".join(result["Additional Skills"]))
    else:
        st.write("No additional recognised skills found.")

    st.subheader("Evidence from the resume")
    evidence = result.get("Skill Evidence", {})
    if evidence:
        for skill, snippets in evidence.items():
            with st.container(border=True):
                st.markdown(f"**{skill}**")
                for snippet in snippets:
                    st.write(f"“{snippet}”")
    else:
        st.info("No supporting resume sentences were found for detected matched skills.")


def _normalise_skill_text(value):
    return str(value).strip().casefold()


def _candidate_evidence_for_skill(candidate, skill):
    """Return exact evidence snippets stored for a detected skill."""
    evidence = candidate.get("Skill Evidence", {})
    for detected_skill, snippets in evidence.items():
        if _normalise_skill_text(detected_skill) == _normalise_skill_text(skill):
            return list(snippets or [])
    return []


def _candidate_skill_evidence_summary(candidates, skill):
    """Compare candidates by resume evidence, not by an unsupported experience claim."""
    rows = []
    for candidate in candidates:
        snippets = _candidate_evidence_for_skill(candidate, skill)
        rows.append(
            {
                "Candidate": candidate["Candidate"],
                "Evidence count": len(snippets),
                "Evidence": snippets,
                "Similarity (%)": candidate["Similarity (%)"],
                "Skill Match (%)": candidate["Skill Match (%)"],
            }
        )
    rows.sort(key=lambda row: (row["Evidence count"], row["Similarity (%)"]), reverse=True)
    return rows


def _extract_requested_skill(question, candidates):
    """Find a skill explicitly mentioned in the question using detected skill labels."""
    q = question.casefold()
    skills = set()
    for candidate in candidates:
        skills.update(candidate.get("Skill Evidence", {}).keys())
        skills.update(candidate.get("Matched Skills", []))
        skills.update(candidate.get("Missing Skills", []))
        skills.update(candidate.get("Additional Skills", []))

    matches = [skill for skill in skills if _normalise_skill_text(skill) in q]
    return max(matches, key=len) if matches else None


def _format_candidate_comparison(candidates):
    ordered = sorted(candidates, key=lambda item: item["Similarity (%)"], reverse=True)
    lines = ["### Conclusion", ""]
    if ordered:
        best = ordered[0]
        lines.append(
            f"**{best['Candidate']}** has the highest semantic similarity "
            f"({best['Similarity (%)']:.2f}%) in this analysis."
        )
    lines.extend(["", "### Candidate comparison", ""])
    for rank, item in enumerate(ordered, start=1):
        matched = ", ".join(item["Matched Skills"]) or "No recognised matched skills"
        missing = ", ".join(item["Missing Skills"]) or "No recognised missing skills"
        lines.append(
            f"**{rank}. {item['Candidate']}** — semantic similarity "
            f"{item['Similarity (%)']:.2f}%; required-skill coverage "
            f"{item['Skill Match (%)']:.2f}%."
        )
        lines.append(f"- Matched skills: {matched}")
        lines.append(f"- Missing detected skills: {missing}")
    lines.extend(
        [
            "",
            "### Limitation",
            "This ordering uses semantic similarity. It is not a hiring recommendation "
            "and does not measure overall ability, depth of experience, or interview performance.",
        ]
    )
    return "\n".join(lines)


# --------------------------- TALENTIQ ASSISTANT ---------------------------

def career_assistant_reply(question, mode, analysis_data):
    """Answer from the current analysis only; never infer undocumented experience."""
    q = question.strip().casefold()
    if not q:
        return "Please enter a question about this resume analysis."

    if mode == "Recruiter":
        candidates = analysis_data.get("results", []) if analysis_data else []
        if not candidates:
            return "Please analyse at least one candidate resume first."

        # Compare the actual stored evidence for a named skill.
        requested_skill = _extract_requested_skill(question, candidates)
        evidence_intent = any(
            term in q for term in ["evidence", "experience", "strongest", "best at", "who has", "show"]
        )
        if requested_skill and evidence_intent:
            comparison = _candidate_skill_evidence_summary(candidates, requested_skill)
            lines = [
                f"### Conclusion: documented {requested_skill} evidence",
                "",
            ]
            if comparison and comparison[0]["Evidence count"] > 0:
                top = comparison[0]
                lines.append(
                    f"**{top['Candidate']}** has the most retrieved {requested_skill} "
                    f"evidence in the uploaded resumes ({top['Evidence count']} snippet(s))."
                )
            else:
                lines.append(
                    f"No supporting {requested_skill} evidence was retrieved for the uploaded candidates."
                )
            lines.extend(["", "### Candidate comparison", ""])
            for row in comparison:
                lines.append(
                    f"**{row['Candidate']}** — {row['Evidence count']} retrieved evidence snippet(s)."
                )
                if row["Evidence"]:
                    lines.extend([f"- “{snippet}”" for snippet in row["Evidence"]])
                else:
                    lines.append("- No supporting snippet was retrieved.")
            lines.extend(
                [
                    "",
                    "### Limitation",
                    "This compares the evidence snippets retrieved by the current skill rules. "
                    "The number of snippets does not prove greater proficiency, duration of "
                    "experience, or real-world performance. Review the original resumes.",
                ]
            )
            return "\n".join(lines)

        if any(term in q for term in ["compare", "rank", "top candidate", "best match", "who is best"]):
            return _format_candidate_comparison(candidates)

        if any(term in q for term in ["missing skill", "skill gap", "skills missing", "gap"]):
            lines = ["### Candidate skill gaps", ""]
            for item in candidates:
                missing = ", ".join(item["Missing Skills"]) if item["Missing Skills"] else "No missing recognised skills detected"
                lines.append(f"**{item['Candidate']}** — {missing}")
            lines.extend(
                [
                    "",
                    "A missing detection does not prove that a candidate lacks a skill; "
                    "the skill may be described differently or omitted from the resume.",
                ]
            )
            return "\n".join(lines)

        if any(term in q for term in ["why", "match", "suitable", "fit", "reason"]):
            lines = ["### Matching overview", ""]
            for item in candidates:
                matched = ", ".join(item["Matched Skills"]) if item["Matched Skills"] else "No recognised required skills matched"
                lines.append(
                    f"**{item['Candidate']}**: semantic similarity "
                    f"{item['Similarity (%)']:.2f}%; required-skill coverage "
                    f"{item['Skill Match (%)']:.2f}%. Matched skills: {matched}."
                )
            lines.extend(
                [
                    "",
                    "These figures describe textual relevance and detected skill coverage; "
                    "they do not measure overall ability or predict hiring success.",
                ]
            )
            return "\n".join(lines)

        if requested_skill:
            comparison = _candidate_skill_evidence_summary(candidates, requested_skill)
            lines = [f"### Retrieved {requested_skill} evidence", ""]
            for row in comparison:
                lines.append(f"**{row['Candidate']}**")
                if row["Evidence"]:
                    lines.extend([f"- “{snippet}”" for snippet in row["Evidence"]])
                else:
                    lines.append("- No supporting evidence was retrieved.")
            return "\n".join(lines)

        return (
            "I can compare candidates, explain matching scores, list skill gaps, or compare "
            "resume evidence for a skill. Try: “Compare candidates”, “Who has the strongest "
            "documented Python evidence?”, or “Which skills are missing?”"
        )

    # Candidate mode
    result = analysis_data
    if not result:
        return "Please analyse your resume against a target job description first."

    if any(term in q for term in ["missing", "gap", "lack", "not have"]):
        missing = result["Missing Skills"]
        return (
            "### Detected skill gaps\n\n"
            "The recognised required skills not detected in your resume are: "
            + (", ".join(missing) if missing else "None were detected as missing.")
            + "\n\nA missing detection does not prove that you lack the skill. Check whether "
            "your resume clearly describes relevant projects, coursework, or experience."
        )

    if any(term in q for term in ["evidence", "proof", "where", "show"]):
        evidence = result.get("Skill Evidence", {})
        if evidence:
            lines = ["### Evidence retrieved from your resume", ""]
            requested = _extract_requested_skill(question, [result])
            for skill, snippets in evidence.items():
                if requested is None or _normalise_skill_text(skill) == _normalise_skill_text(requested):
                    lines.append(f"**{skill}**")
                    lines.extend([f"- “{snippet}”" for snippet in snippets])
            if len(lines) > 2:
                return "\n".join(lines)
        return "No supporting resume sentences were returned for the detected matched skills."

    if any(term in q for term in ["improve", "next step", "what should", "recommend", "better"]):
        missing = result["Missing Skills"]
        if missing:
            lines = ["### Suggested resume improvements", ""]
            for skill in missing:
                lines.append(
                    f"- **{skill}:** If you genuinely have this skill, add a specific project, "
                    "coursework, or work example explaining how you used it. Include your "
                    "actual contribution and outcome where you can substantiate them."
                )
            lines.extend(
                [
                    "",
                    "Do not add skills or experience you cannot demonstrate. If you have not "
                    "learned a required skill, treat it as a learning priority rather than "
                    "claiming it on your resume.",
                ]
            )
            return "\n".join(lines)
        return (
            "No missing required skills were detected by the current skill rules. Review the "
            "job responsibilities and make sure your resume gives concrete, truthful examples "
            "of how you used the matched skills."
        )

    if any(term in q for term in ["score", "similarity", "match", "fit", "why"]):
        matched = ", ".join(result["Matched Skills"]) if result["Matched Skills"] else "No recognised required skills matched"
        missing = ", ".join(result["Missing Skills"]) if result["Missing Skills"] else "None detected"
        return (
            f"Your semantic similarity is {result['Similarity (%)']:.2f}% and recognised "
            f"required-skill coverage is {result['Skill Match (%)']:.2f}%. "
            f"Matched skills: {matched}. Missing detected skills: {missing}. "
            "Semantic similarity measures textual relevance; skill coverage measures detected "
            "required skills. Neither score is a hiring probability."
        )

    return (
        "I can explain your scores, list missing skills, show resume evidence, or suggest "
        "resume improvements. Try: “Why is my match score this?”, "
        "“Which skills are missing?”, or “How can I improve my resume?”"
    )


def show_career_assistant(mode, analysis_data):
    st.divider()
    heading = "💬 TalentIQ Recruiter Assistant" if mode == "Recruiter" else "💬 TalentIQ Career Assistant"
    st.markdown(f"### {heading}")
    st.caption(
        "Answers are generated from the current analysis and retrieved resume evidence. "
        "The assistant does not independently verify a candidate's actual proficiency."
    )

    history_key = f"assistant_history_{mode.lower()}"
    for message in st.session_state[history_key]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    with st.form(key=f"assistant_form_{mode.lower()}", clear_on_submit=True):
        question = st.text_input(
            "Your question",
            placeholder=(
                "e.g. How can I improve my resume?"
                if mode == "Candidate"
                else "e.g. Who has the strongest documented Python evidence?"
            ),
        )
        submitted = st.form_submit_button("Ask TalentIQ", type="primary")

    if submitted and question.strip():
        answer = career_assistant_reply(question, mode, analysis_data)
        st.session_state[history_key].append({"role": "user", "content": question.strip()})
        st.session_state[history_key].append({"role": "assistant", "content": answer})
        st.rerun()


# --------------------------- SIDEBAR ---------------------------

with st.sidebar:
    st.markdown("## 🎯 TalentIQ")
    st.caption("Recruitment & Career Intelligence")
    st.divider()

    if st.button("🏠 Home", use_container_width=True):
        st.session_state.mode = "Home"
        st.rerun()
    if st.button("🏢 Recruiter Mode", use_container_width=True):
        st.session_state.mode = "Recruiter"
        st.rerun()
    if st.button("👤 Candidate Mode", use_container_width=True):
        st.session_state.mode = "Candidate"
        st.rerun()

    st.divider()
    st.caption("AI-assisted analysis. Final decisions must remain with people.")


# --------------------------- HOME ---------------------------

if st.session_state.mode == "Home":
    show_hero(
        "TalentIQ",
        "Explainable AI-powered recruitment and career intelligence platform",
    )
    st.markdown("### Choose how you want to use the platform")
    st.write(
        "Separate workflows for hiring teams and job seekers, powered by the same "
        "resume-analysis engine."
    )
    recruiter, candidate = st.columns(2, gap="large")

    with recruiter:
        with st.container(border=True):
            st.markdown("## 🏢 Recruiter")
            st.write("Screen and compare multiple candidate resumes against a job description.")
            st.markdown(
                "- Multiple PDF resume analysis\n"
                "- Candidate ranking\n"
                "- Required-skill gap analysis\n"
                "- Evidence-based candidate comparison\n"
                "- Downloadable ranking report"
            )
            if st.button("Open Recruiter Portal", type="primary", use_container_width=True):
                st.session_state.mode = "Recruiter"
                st.rerun()

    with candidate:
        with st.container(border=True):
            st.markdown("## 👤 Candidate")
            st.write("Understand how your resume aligns with a target job description.")
            st.markdown(
                "- Personal resume analysis\n"
                "- Job-description matching\n"
                "- Matched and missing skills\n"
                "- Resume evidence review\n"
                "- Actionable improvement suggestions"
            )
            if st.button("Open Candidate Portal", use_container_width=True):
                st.session_state.mode = "Candidate"
                st.rerun()

    st.divider()
    st.markdown("### Shared analysis engine")
    cols = st.columns(4)
    for col, label in zip(
        cols,
        ["PDF text extraction", "Sentence embeddings", "Skill-gap analysis", "Evidence retrieval"],
    ):
        col.info(label)
    st.caption(
        "This application reuses the existing Sentence-Transformer matching and "
        "rule-based skill-analysis components."
    )


# --------------------------- RECRUITER MODE ---------------------------

elif st.session_state.mode == "Recruiter":
    show_hero(
        "Recruiter Workspace",
        "Analyse multiple resumes, review skill coverage and compare candidates.",
    )
    st.info(
        "Use this as a decision-support tool. Review original resumes and apply "
        "human judgement; scores are not hiring probabilities."
    )
    st.caption(
        "Workflow: paste the job description → upload PDF resumes → analyse → "
        "review scores, detected skills and supporting evidence → export the ranking."
    )
    st.warning(
        "For demonstrations, use sample or consented resumes. Avoid uploading "
        "confidential personal documents unnecessarily."
    )

    st.markdown("### 1. Job description")
    job_description = st.text_area(
        "Enter the job description",
        height=180,
        key="recruiter_job_description",
        placeholder="Describe the role, responsibilities and required skills.",
    )

    st.markdown("### 2. Upload candidate resumes")
    uploaded_files = st.file_uploader(
        "Upload one or more PDF resumes",
        type=["pdf"],
        accept_multiple_files=True,
        key="recruiter_resumes",
        help="Text-based PDFs are supported. Scanned PDFs may require OCR.",
    )

    if uploaded_files:
        st.caption(f"{len(uploaded_files)} PDF file(s) selected.")

    if st.button("Analyse candidates", type="primary", use_container_width=True):
        if not job_description.strip():
            st.error("Please enter a job description.")
        elif not uploaded_files:
            st.error("Please upload at least one PDF resume.")
        else:
            results, errors, duplicates = [], [], []
            seen_hashes = {}
            seen_names = {}

            progress = st.progress(0.0, text="Starting analysis...")
            for index, uploaded in enumerate(uploaded_files):
                pdf_bytes = uploaded.getvalue()
                digest = hashlib.sha256(pdf_bytes).hexdigest()

                if digest in seen_hashes:
                    duplicates.append(
                        {
                            "Duplicate file": uploaded.name,
                            "Same content as": seen_hashes[digest],
                        }
                    )
                else:
                    seen_hashes[digest] = uploaded.name
                    try:
                        # Disambiguate repeated filenames containing different PDFs.
                        seen_names[uploaded.name] = seen_names.get(uploaded.name, 0) + 1
                        occurrence = seen_names[uploaded.name]
                        label = (
                            uploaded.name
                            if occurrence == 1
                            else f"{uploaded.name} ({occurrence})"
                        )
                        results.append(
                            analyse_resume_bytes(
                                pdf_bytes,
                                uploaded.name,
                                candidate_label=label,
                                job_description=job_description,
                            )
                        )
                    except Exception as exc:
                        errors.append({"Candidate": uploaded.name, "Error": str(exc)})

                progress.progress(
                    (index + 1) / len(uploaded_files),
                    text=f"Processed {index + 1} of {len(uploaded_files)} uploaded files",
                )

            progress.empty()
            results.sort(key=lambda item: item["Similarity (%)"], reverse=True)
            st.session_state.recruiter_results = {
                "results": results,
                "errors": errors,
                "duplicates": duplicates,
            }
            st.session_state.assistant_history_recruiter = []

    saved = st.session_state.recruiter_results
    if saved is not None:
        if st.button("🧹 Clear recruiter analysis", use_container_width=False):
            st.session_state.recruiter_results = None
            st.session_state.assistant_history_recruiter = []
            st.rerun()

        results = saved["results"]
        errors = saved["errors"]
        duplicates = saved.get("duplicates", [])

        if duplicates:
            st.markdown("### Duplicate files skipped")
            st.caption(
                "Files with identical PDF content are analysed only once, even if their filenames differ."
            )
            st.dataframe(pd.DataFrame(duplicates), use_container_width=True, hide_index=True)

        if results:
            st.divider()
            st.markdown("### 3. Candidate ranking")
            average = sum(item["Similarity (%)"] for item in results) / len(results)
            gaps = sum(bool(item["Missing Skills"]) for item in results)

            m1, m2, m3 = st.columns(3)
            m1.metric("Unique resumes analysed", len(results))
            m2.metric("Average similarity", f"{average:.2f}%")
            m3.metric("Candidates with detected skill gaps", gaps)

            table = pd.DataFrame(
                [
                    {
                        "Rank": rank,
                        "Candidate": item["Candidate"],
                        "Similarity (%)": round(item["Similarity (%)"], 2),
                        "Skill Match (%)": round(item["Skill Match (%)"], 2),
                    }
                    for rank, item in enumerate(results, start=1)
                ]
            )
            st.dataframe(table, use_container_width=True, hide_index=True)
            st.download_button(
                "⬇️ Download candidate ranking (CSV)",
                data=table.to_csv(index=False).encode("utf-8"),
                file_name="candidate_ranking.csv",
                mime="text/csv",
            )
            show_score_explanation()

            st.divider()
            st.markdown("### 4. Explainable candidate analysis")
            for rank, item in enumerate(results, start=1):
                with st.expander(
                    f"Rank {rank} · {item['Candidate']} · "
                    f"Similarity {item['Similarity (%)']:.2f}%"
                ):
                    left, right = st.columns(2)
                    left.metric("Semantic similarity", f"{item['Similarity (%)']:.2f}%")
                    right.metric("Required-skill coverage", f"{item['Skill Match (%)']:.2f}%")
                    show_score_explanation()
                    show_skill_analysis(item)

        if errors:
            st.markdown("### Resumes requiring attention")
            for item in errors:
                st.warning(f"{item['Candidate']}: {item['Error']}")

        if not results:
            st.error("No resumes could be analysed successfully. Review the errors above.")

        if results:
            show_career_assistant("Recruiter", saved)


# --------------------------- CANDIDATE MODE ---------------------------

elif st.session_state.mode == "Candidate":
    show_hero(
        "Candidate Career Workspace",
        "Understand how your resume aligns with a job you want to apply for.",
    )
    st.info(
        "Feedback is based only on your uploaded resume and the job description. "
        "It does not guarantee interviews or employment."
    )
    st.caption(
        "Workflow: paste the target job description → upload your PDF → analyse → "
        "review matched skills, gaps, evidence and improvement suggestions."
    )
    st.warning(
        "Use a resume you are comfortable sharing with this demo. Avoid including "
        "unnecessary sensitive personal information."
    )

    st.markdown("### 1. Your target job")
    target_job = st.text_area(
        "Paste the target job description",
        height=190,
        key="candidate_job_description",
        placeholder="Paste the complete job description for the role you are targeting.",
    )

    st.markdown("### 2. Upload your resume")
    resume_file = st.file_uploader(
        "Upload your resume in PDF format",
        type=["pdf"],
        accept_multiple_files=False,
        key="candidate_resume",
        help="Text-based PDFs are supported. Scanned PDFs may require OCR.",
    )

    if st.button("Analyse my resume", type="primary", use_container_width=True):
        if not target_job.strip():
            st.error("Please paste a target job description.")
        elif resume_file is None:
            st.error("Please upload your resume.")
        else:
            with st.spinner("Analysing your resume..."):
                try:
                    st.session_state.candidate_result = analyse_one_resume(
                        resume_file, target_job
                    )
                    st.session_state.assistant_history_candidate = []
                except Exception as exc:
                    st.session_state.candidate_result = None
                    st.error(f"Could not analyse this resume: {exc}")

    result = st.session_state.candidate_result
    if result:
        if st.button("🧹 Clear candidate analysis", use_container_width=False):
            st.session_state.candidate_result = None
            st.session_state.assistant_history_candidate = []
            st.rerun()

        st.divider()
        st.markdown("### 3. Your resume analysis")
        left, right = st.columns(2)
        left.metric("Semantic similarity", f"{result['Similarity (%)']:.2f}%")
        right.metric("Required-skill coverage", f"{result['Skill Match (%)']:.2f}%")
        show_score_explanation()
        show_skill_analysis(result)

        st.divider()
        st.markdown("### 4. Suggested next steps")
        missing = result["Missing Skills"]
        if missing:
            st.write(
                "Review these required skills. If you genuinely have experience with them, "
                "make the relevant evidence clearer in your resume:"
            )
            for skill in missing:
                st.write(
                    f"- **{skill}** — add a truthful project, coursework, or experience example "
                    "if applicable. Explain what you did rather than listing the skill alone."
                )
        else:
            st.success(
                "The skill detector did not identify missing required skills. Review the job "
                "responsibilities and ensure your resume clearly supports your experience."
            )

        if result["Matched Skills"]:
            st.write(
                "Make sure your resume explains how you used "
                + ", ".join(result["Matched Skills"])
                + " in projects, coursework, or work experience."
            )

        show_career_assistant("Candidate", result)


st.divider()
st.caption(
    "TalentIQ · Explainable AI-powered Recruitment & Career Intelligence "
    "| AI-assisted decision support with human review"
)
