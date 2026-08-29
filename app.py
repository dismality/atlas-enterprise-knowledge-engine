from __future__ import annotations

import base64
import tempfile
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from atlas.config import Settings
from atlas.domain import Classification, DocumentInput, UserContext
from atlas.evaluation import evaluation_rows, load_evaluation_set, run_evaluation
from atlas.service import KnowledgeService

ROOT = Path(__file__).parent
HERO_PATH = ROOT / "docs" / "assets" / "atlas-hero.png"
EVAL_PATH = ROOT / "sample_data" / "evaluation_set.json"
SAMPLE_MANIFEST = ROOT / "sample_data" / "manifest.json"


PERSONAS = {
    "Alex · Operations": UserContext(
        "alex@atlas.demo", "Alex", "Operations", Classification.INTERNAL
    ),
    "Maya · People manager": UserContext(
        "maya@atlas.demo", "Maya", "People", Classification.CONFIDENTIAL
    ),
    "Luis · Finance analyst": UserContext(
        "luis@atlas.demo", "Luis", "Finance", Classification.RESTRICTED
    ),
    "Priya · Knowledge admin": UserContext(
        "priya@atlas.demo",
        "Priya",
        "Company",
        Classification.RESTRICTED,
        is_admin=True,
    ),
}


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        :root { --ink: #13233a; --muted: #627083; --cyan: #1ab8c5; --amber: #eaa849; }
        .stApp { background: #f5f7f8; color: var(--ink); }
        [data-testid="stSidebar"] { background: #0b1829; }
        [data-testid="stSidebar"] * { color: #f4f7fa !important; }
        [data-testid="stSidebar"] [data-baseweb="select"] > div {
          background: #142941 !important; border-color: #30465d !important;
        }
        [data-testid="stSidebar"] [data-testid="stSelectbox"] [role="group"] {
          background: #142941 !important; border-color: #30465d !important;
        }
        [data-testid="stSidebar"] [data-baseweb="select"] input,
        [data-testid="stSidebar"] [data-baseweb="select"] span { color: #f4f7fa !important; }
        [data-testid="stSidebar"] .stRadio label { padding: .22rem 0; }
        header[data-testid="stHeader"] { display: none; }
        .block-container { max-width: 1180px; padding-top: 2rem; padding-bottom: 5rem; }
        .hero {
          min-height: 360px; border-radius: 24px; padding: 42px;
          display: flex; flex-direction: column; justify-content: flex-end;
          background-size: cover; background-position: center;
          box-shadow: 0 24px 60px rgba(17, 35, 58, .17); margin-bottom: 28px;
          position: relative; overflow: hidden;
        }
        .hero:before { content: ""; position: absolute; inset: 0;
          background: linear-gradient(90deg, rgba(4,16,31,.95) 0%, rgba(4,16,31,.72) 43%, rgba(4,16,31,.1) 78%); }
        .hero > * { position: relative; max-width: 580px; color: white; }
        .eyebrow { text-transform: uppercase; letter-spacing: .14em; font-weight: 700;
          color: #5ce0e5 !important; font-size: .76rem; }
        .hero h1 { font-size: 3.25rem; line-height: 1.02; margin: .45rem 0 1rem; }
        .hero p { color: #d9e1e9; font-size: 1.07rem; line-height: 1.55; }
        .trust-strip { display:flex; gap:14px; flex-wrap:wrap; margin-top:12px; }
        .trust-pill { background:rgba(255,255,255,.11); border:1px solid rgba(255,255,255,.18);
          border-radius:999px; padding:7px 12px; color:#eef6f8; font-size:.8rem; }
        .answer-card { background:white; border:1px solid #dce4e8; border-radius:18px;
          padding:24px; box-shadow:0 10px 26px rgba(18,39,60,.06); }
        .abstain-card { background:#fff8ec; border:1px solid #f0d29b; border-radius:18px; padding:24px; }
        .source-chip { display:inline-block; background:#e8f7f7; color:#087b83; border-radius:6px;
          padding:3px 8px; margin-right:6px; font-size:.76rem; font-weight:700; }
        .feature-card { background:white; border:1px solid #e0e6ea; border-radius:16px; padding:20px;
          min-height:155px; }
        .feature-card h4 { margin:0 0 8px; }
        .feature-card p { color:#647286; line-height:1.5; }
        .status-live { color:#117c62; font-weight:700; }
        .status-local { color:#956017; font-weight:700; }
        [data-testid="stMetric"] { background:white; border:1px solid #e1e7ea; padding:14px 16px;
          border-radius:14px; box-shadow:0 6px 18px rgba(18,39,60,.04); }
        .small-note { color:#6d7888; font-size:.84rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def hero_background() -> str:
    if not HERO_PATH.exists():
        return "linear-gradient(135deg,#09182b,#0f5262)"
    encoded = base64.b64encode(HERO_PATH.read_bytes()).decode()
    return f"url(data:image/png;base64,{encoded})"


@st.cache_resource(show_spinner=False)
def get_service() -> KnowledgeService:
    return KnowledgeService(Settings())


def load_sample_library(service: KnowledgeService) -> list[dict]:
    import json

    manifest = json.loads(SAMPLE_MANIFEST.read_text(encoding="utf-8"))
    results = []
    for item in manifest:
        source = ROOT / "sample_data" / item.pop("file")
        metadata = dict(item)
        metadata["classification"] = Classification.from_value(metadata["classification"])
        results.append(service.ingest(DocumentInput(path=source, **metadata)))
    return results


def render_sidebar(service: KnowledgeService) -> tuple[str, UserContext]:
    st.sidebar.markdown("## ATLAS")
    st.sidebar.caption("Enterprise knowledge, with evidence.")
    st.sidebar.markdown("---")
    page = st.sidebar.radio(
        "Workspace",
        ["Ask Atlas", "Knowledge library", "Trust center", "Evaluation lab", "Business impact"],
        label_visibility="collapsed",
    )
    st.sidebar.markdown("---")
    persona_name = st.sidebar.selectbox("Demo persona", list(PERSONAS))
    persona = PERSONAS[persona_name]
    st.sidebar.caption(
        f"{persona.department} · {persona.clearance.label} clearance"
        + (" · Admin" if persona.is_admin else "")
    )
    if service.settings.live_model_enabled:
        st.sidebar.markdown(
            '<span class="status-live">● OpenAI mode</span>', unsafe_allow_html=True
        )
    else:
        st.sidebar.markdown(
            '<span class="status-local">● Private local demo</span>', unsafe_allow_html=True
        )
    st.sidebar.caption(f"Embeddings: {service.embedding_mode}")
    return page, persona


def render_empty_state(service: KnowledgeService) -> bool:
    if service.store.count():
        return False
    st.info(
        "Your knowledge library is empty. Load the fictional Atlas Group policy pack to try the product."
    )
    if st.button("Load sample policy library", type="primary"):
        with st.spinner("Classifying, chunking, and indexing sample policies…"):
            load_sample_library(service)
        st.success("Sample policy library indexed locally.")
        st.rerun()
    return True


def render_ask(service: KnowledgeService, persona: UserContext) -> None:
    st.markdown(
        f"""
        <section class="hero" style="background-image:{hero_background()}">
          <div class="eyebrow">Enterprise knowledge intelligence</div>
          <h1>Answers your teams can defend.</h1>
          <p>Atlas turns approved business documents into permission-aware answers with page-level evidence, confidence gates, and a complete audit trail.</p>
          <div class="trust-strip">
            <span class="trust-pill">Cited by default</span>
            <span class="trust-pill">Access-aware retrieval</span>
            <span class="trust-pill">Safe abstention</span>
          </div>
        </section>
        """,
        unsafe_allow_html=True,
    )
    metrics = service.registry.metrics()
    cols = st.columns(4)
    cols[0].metric("Approved documents", metrics["documents"])
    cols[1].metric("Knowledge chunks", metrics["chunks"])
    cols[2].metric("Questions audited", metrics["answers"])
    cols[3].metric("Abstention rate", f"{metrics['abstention_rate']:.0%}")

    st.markdown("### Ask an approved-source question")
    st.caption(
        f"Answering as **{persona.display_name}** in **{persona.department}** with "
        f"**{persona.clearance.label}** clearance."
    )
    question = st.text_area(
        "Question",
        value="What approvals are required for a purchase over $50,000?",
        height=100,
        placeholder="Ask about a policy, process, or approved business document…",
    )
    quick_prompts = st.columns(3)
    quick_prompts[0].caption("Try: What is the daily meal allowance in Singapore?")
    quick_prompts[1].caption("Try: When must a security incident be reported?")
    quick_prompts[2].caption("Try: What is our pet insurance policy?")

    if render_empty_state(service):
        return

    if st.button("Find an evidence-backed answer", type="primary", use_container_width=True):
        if not question.strip():
            st.warning("Enter a question first.")
            return
        with st.spinner("Checking permissions and retrieving approved evidence…"):
            answer = service.ask(question.strip(), persona)
        st.session_state["last_answer"] = answer

    answer = st.session_state.get("last_answer")
    if not answer:
        return
    css_class = "abstain-card" if answer.abstained else "answer-card"
    label = "Evidence threshold not met" if answer.abstained else "Grounded answer"
    safe_answer = escape(answer.text).replace("\n", "<br/>")
    st.markdown(
        f'<div class="{css_class}"><span class="source-chip">{label}</span><p>{safe_answer}</p></div>',
        unsafe_allow_html=True,
    )
    meta = st.columns(3)
    meta[0].metric("Confidence", f"{answer.confidence:.0%}")
    meta[1].metric("Response mode", answer.mode)
    meta[2].metric("Latency", f"{answer.latency_ms} ms")
    if answer.evidence:
        st.markdown("#### Evidence trail")
        for index, item in enumerate(answer.evidence, start=1):
            with st.expander(
                f"[{index}] {item.citation} · relevance {item.score:.0%}",
                expanded=index == 1,
            ):
                st.write(item.text)
                st.caption(
                    f"{item.classification.label} · version {item.version or 'unknown'} · "
                    f"semantic {item.semantic_score:.0%} / lexical {item.lexical_score:.0%} / "
                    f"query coverage {item.query_coverage:.0%}"
                )
    feedback = st.columns([1, 1, 5])
    if feedback[0].button("Helpful", disabled=not answer.audit_id):
        service.registry.add_feedback(answer.audit_id, 1)
        st.toast("Feedback recorded")
    if feedback[1].button("Needs work", disabled=not answer.audit_id):
        service.registry.add_feedback(answer.audit_id, -1)
        st.toast("Feedback recorded")


def render_library(service: KnowledgeService) -> None:
    st.title("Knowledge library")
    st.write("Add approved sources with governance metadata before they become retrievable.")
    tab_upload, tab_inventory = st.tabs(["Ingest document", "Document inventory"])
    with tab_upload:
        uploaded = st.file_uploader("PDF, TXT, or Markdown", type=["pdf", "txt", "md"])
        left, right = st.columns(2)
        title = left.text_input("Document title")
        department = right.selectbox(
            "Owning department", ["Company", "People", "Finance", "Operations", "Security"]
        )
        classification = left.selectbox("Classification", [item.label for item in Classification])
        version = right.text_input("Version", value="1.0")
        effective_date = left.date_input("Effective date")
        redact = right.toggle("Redact detected sensitive values", value=True)
        if st.button("Scan and index", type="primary", disabled=uploaded is None or not title):
            suffix = Path(uploaded.name).suffix
            upload_dir = service.settings.data_dir / "uploads"
            upload_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                suffix=suffix, dir=upload_dir, delete=False
            ) as temporary:
                temporary.write(uploaded.getbuffer())
                path = Path(temporary.name)
            result = service.ingest(
                DocumentInput(
                    path=path,
                    title=title,
                    department=department,
                    classification=Classification.from_value(classification),
                    version=version,
                    effective_date=effective_date.isoformat(),
                ),
                redact_sensitive=redact,
            )
            st.success(
                f"Indexed {result['pages']} pages into {result['chunks']} retrievable chunks."
            )
            if sum(result["findings"].values()):
                st.warning(f"Pre-index scan findings: {result['findings']}")
    with tab_inventory:
        documents = service.registry.list_documents()
        if not documents:
            render_empty_state(service)
        else:
            frame = pd.DataFrame(documents)
            display = frame[
                [
                    "title",
                    "department",
                    "classification",
                    "version",
                    "effective_date",
                    "chunk_count",
                    "indexed_at",
                ]
            ].rename(columns=lambda value: value.replace("_", " ").title())
            st.dataframe(display, use_container_width=True, hide_index=True)
            st.caption("Version, ownership, and classification travel with every retrieved chunk.")


def render_trust_center(service: KnowledgeService) -> None:
    st.title("Trust center")
    st.write(
        "Operational controls that make retrieval useful in an enterprise—not just impressive in a demo."
    )
    cards = st.columns(3)
    cards[0].markdown(
        '<div class="feature-card"><h4>Permission-aware retrieval</h4><p>Department and clearance filters run before evidence reaches the language model.</p></div>',
        unsafe_allow_html=True,
    )
    cards[1].markdown(
        '<div class="feature-card"><h4>Evidence threshold</h4><p>Low-support questions are declined instead of completed from model memory.</p></div>',
        unsafe_allow_html=True,
    )
    cards[2].markdown(
        '<div class="feature-card"><h4>Untrusted-content scan</h4><p>Sensitive values can be redacted and suspicious embedded instructions are quarantined.</p></div>',
        unsafe_allow_html=True,
    )
    st.markdown("### Recent answer audits")
    audits = service.registry.recent_audits()
    if not audits:
        st.info("Ask a question to create the first audit record.")
        return
    frame = pd.DataFrame(audits)
    display = frame[
        ["created_at", "department", "question", "confidence", "abstained", "mode", "latency_ms"]
    ].rename(columns=lambda value: value.replace("_", " ").title())
    st.dataframe(display, use_container_width=True, hide_index=True)
    st.caption("User identities are pseudonymized in the audit database.")


def render_evaluation(service: KnowledgeService) -> None:
    st.title("Evaluation lab")
    st.write(
        "Run a versioned question set against retrieval, access controls, abstention, and expected answer terms."
    )
    if render_empty_state(service):
        return
    cases = load_evaluation_set(EVAL_PATH)
    st.caption(f"{len(cases)} deterministic test cases · no live model required")
    if st.button("Run evaluation suite", type="primary"):
        with st.spinner("Testing groundedness and access behavior…"):
            metrics, results = run_evaluation(service, cases)
        st.session_state["evaluation"] = (metrics, results)
    result = st.session_state.get("evaluation")
    if not result:
        return
    metrics, results = result
    columns = st.columns(4)
    columns[0].metric("Pass rate", f"{metrics['pass_rate']:.0%}")
    columns[1].metric("Retrieval hit rate", f"{metrics['retrieval_hit_rate']:.0%}")
    columns[2].metric("Abstention accuracy", f"{metrics['abstention_accuracy']:.0%}")
    columns[3].metric("Average latency", f"{metrics['average_latency_ms']:.0f} ms")
    st.dataframe(pd.DataFrame(evaluation_rows(results)), use_container_width=True, hide_index=True)
    st.caption("These are engineering evaluation results, not claims of production performance.")


def render_business_impact() -> None:
    st.title("Business impact model")
    st.write(
        "Translate retrieval performance into an explicitly modeled—not fabricated—business case."
    )
    left, right = st.columns(2)
    employees = left.number_input("Knowledge workers", 10, 100_000, 500, 10)
    searches_per_week = right.number_input("Information searches per employee / week", 1, 50, 4)
    baseline_minutes = left.slider("Current minutes per search", 1.0, 30.0, 12.0, 0.5)
    atlas_minutes = right.slider("Minutes per search with Atlas", 0.5, 15.0, 3.0, 0.5)
    loaded_hourly_cost = left.number_input("Loaded employee cost (USD/hour)", 10, 500, 55)
    adoption = right.slider("Expected adoption", 0, 100, 60) / 100

    annual_searches = employees * searches_per_week * 48 * adoption
    hours_saved = annual_searches * max(0, baseline_minutes - atlas_minutes) / 60
    value = hours_saved * loaded_hourly_cost
    metric_columns = st.columns(3)
    metric_columns[0].metric("Modeled annual hours recovered", f"{hours_saved:,.0f}")
    metric_columns[1].metric("Modeled productivity value", f"${value:,.0f}")
    metric_columns[2].metric(
        "Retrieval-time reduction",
        f"{(1 - atlas_minutes / baseline_minutes):.0%}" if baseline_minutes else "0%",
    )
    st.info(
        "Portfolio-safe claim: “In a modeled 500-person organization, Atlas could recover "
        f"approximately {hours_saved:,.0f} hours annually at {adoption:.0%} adoption.”"
    )
    st.caption(
        "Assumes 48 working weeks. This calculator makes every input visible so reviewers can challenge the business case."
    )


def main() -> None:
    st.set_page_config(page_title="Atlas · Enterprise Knowledge", page_icon="◆", layout="wide")
    inject_styles()
    service = get_service()
    page, persona = render_sidebar(service)
    if page == "Ask Atlas":
        render_ask(service, persona)
    elif page == "Knowledge library":
        render_library(service)
    elif page == "Trust center":
        render_trust_center(service)
    elif page == "Evaluation lab":
        render_evaluation(service)
    else:
        render_business_impact()


if __name__ == "__main__":
    main()
