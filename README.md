<p align="center">
  <img src="docs/assets/atlas-hero.png" alt="Atlas enterprise knowledge intelligence" width="100%" />
</p>

# Atlas · Enterprise Knowledge Engine

**A permission-aware RAG system that gives employees evidence-backed answers from approved business documents—and declines to guess when the evidence is weak.**

Atlas is a portfolio-grade Python product designed around a real enterprise problem: valuable knowledge is buried across policies and manuals, while generic AI chat tools can expose restricted information or fabricate authoritative-sounding answers. It supports PDF, Markdown, and text uploads; preserves page-level provenance; enforces access before generation; cites evidence; audits every answer; and ships with an evaluation suite and an honest business-impact model.

> This repository uses fictional Atlas Group policies and modeled impact assumptions. It does not claim production outcomes or represent a real organization.

![Atlas answer workspace](docs/screenshots/atlas-home.png)

## Why this is not another “chat with PDF” clone

Most document-chat demos stop at upload → vector search → answer. Atlas treats retrieval as an enterprise product with governance, safety, evaluation, and adoption concerns.

| Feature | What it does | Why it is included / recruiter signal |
|---|---|---|
| Hybrid retrieval | Combines Chroma cosine similarity with BM25-style lexical matching. | Enterprise questions often contain exact policy terms, thresholds, and acronyms. Combining signals is more robust than relying on embeddings alone and demonstrates retrieval-system judgment. |
| Page-level citations | Every chunk retains title, page, version, owner, and classification. Answers use numbered citations and expose the source text. | A policy answer must be reviewable. Provenance turns the model output into a decision-support artifact rather than an unsupported assertion. |
| Confidence gate and abstention | Atlas refuses to answer when retrieval support falls below a configurable threshold. | The correct business behavior is sometimes “I do not know.” This directly addresses hallucination risk and shows that product quality is broader than answer fluency. |
| Permission-aware retrieval | Department and clearance checks run before evidence is sent to a model. | Filtering after generation is a data leak. Enforcing authorization at retrieval shows security-by-design thinking. |
| Private local mode | Deterministic local feature-hash embeddings and extractive answers work without an API key. | Reviewers can run the project immediately, and privacy-sensitive teams can evaluate the workflow before approving external model access. |
| Optional OpenAI mode | Uses the Responses API for grounded generation and `text-embedding-3-small` for embeddings; response storage is disabled. | Demonstrates a current production API boundary without making the demo dependent on paid credentials. The provider abstraction also makes later model substitution straightforward. |
| Pre-index content scan | Detects common sensitive identifiers, optionally redacts them, and quarantines chunks containing prompt-injection phrases. | Uploaded documents are untrusted input. Scanning before indexing reduces the chance that sensitive or malicious content becomes retrievable. |
| Version and ownership metadata | Records the document version, effective date, department, type, and indexing timestamp. | Enterprise answers are only useful when users can tell whether the underlying policy is current and who owns it. |
| Audit trail and feedback | Records a pseudonymous user key, question, answer, evidence IDs, confidence, mode, and latency. | Supports incident review, quality analysis, adoption measurement, and future human-feedback loops without storing plain user identifiers. |
| Evaluation lab | Runs versioned questions that test retrieval hits, expected answer terms, access behavior, abstention, and latency. | RAG quality cannot be managed by visually inspecting a few answers. A repeatable eval set shows an AI product-management mindset. |
| Business-impact calculator | Makes workforce size, search frequency, time saved, adoption, and labor cost explicit. | Recruiters see how technical performance maps to an economic case. Visible assumptions avoid fabricated “saved 80%” claims. |
| Demo personas | Switch between employees, functional specialists, and an administrator. | Makes otherwise invisible authorization behavior easy to demonstrate in an interview. |

![Atlas trust center and audit trail](docs/screenshots/atlas-trust-center.png)

## Product walkthrough

1. A knowledge administrator uploads an approved document and assigns ownership, version, effective date, and classification.
2. Atlas extracts page-aware text, detects sensitive values and suspicious instructions, then creates overlapping, heading-aware chunks.
3. Chroma stores vectors and metadata locally. The governance registry stores document and audit metadata in SQLite.
4. When an employee asks a question, Atlas eliminates inaccessible or quarantined chunks before ranking evidence.
5. Hybrid retrieval blends semantic similarity with exact-term relevance.
6. A confidence threshold decides whether to answer or abstain.
7. The local extractive path or optional OpenAI Responses API produces an answer constrained to the approved evidence.
8. The user can inspect each cited passage, while administrators can review the pseudonymous audit trail and run a repeatable evaluation suite.

```mermaid
flowchart LR
    A[PDF / Markdown / TXT] --> B[Page-aware parser]
    B --> C[Sensitive-data and injection scan]
    C --> D[Heading-aware chunking]
    D --> E[(Chroma vectors)]
    D --> F[(SQLite governance registry)]
    Q[Employee question + persona] --> G[Access-control filter]
    E --> G
    G --> H[Hybrid semantic + lexical ranker]
    H --> I{Evidence threshold}
    I -->|Weak| J[Safe abstention]
    I -->|Supported| K[Local or OpenAI grounded answer]
    K --> L[Citations + audit + feedback]
    J --> L
```

## Technology choices

- **Python 3.11+** is the primary language across parsing, retrieval, model integration, evaluation, tests, and UI orchestration.
- **Streamlit** keeps the portfolio demo fast to run and lets reviewers focus on product behavior rather than frontend boilerplate.
- **ChromaDB** provides a persistent local vector index suitable for a self-contained demonstration.
- **LangChain Text Splitters** handle recursive, heading-aware chunk boundaries without hiding retrieval or orchestration behind a large framework.
- **SQLite** holds auditable governance data with no external infrastructure requirement.
- **OpenAI Python SDK** is an optional provider for embeddings and grounded response generation.
- **pytest and Ruff** enforce behavior and code quality in GitHub Actions.
- **Docker** packages the app and persists the local index in a named volume.

The architecture intentionally avoids an oversized agent framework. Retrieval, authorization, confidence, generation, and auditing are explicit Python services, which makes the important design decisions inspectable in a technical interview.

## Quick start

### Local private demo

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m scripts.seed_demo
streamlit run app.py
```

Open `http://localhost:8501`. No API key is required.

### Optional OpenAI mode

Copy `.env.example` to `.env`, then configure:

```dotenv
OPENAI_API_KEY=your_key_here
ATLAS_USE_OPENAI=true
OPENAI_CHAT_MODEL=gpt-5-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

Never commit `.env`. Atlas calls the Responses API with `store=False`. Review the current [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data) with your legal and security teams before using real enterprise documents.

Changing embedding providers requires rebuilding the Chroma collection because vectors from different models do not share a coordinate space. For a fresh local index, remove the ignored `.atlas` directory and re-run the seed script.

### Docker

```powershell
docker compose up --build
```

The `atlas-data` volume keeps the index and audit database between restarts.

## Demonstration script for interviews

1. Load the sample library and ask as **Alex · Operations**: “What approvals are required for a purchase over $50,000?” Open the evidence and point to the exact threshold.
2. Ask about the confidential bonus target as Alex. Atlas should abstain because the only relevant source is not accessible.
3. Switch to **Maya · People manager** and ask again. The authorized evidence becomes available.
4. Ask about pet insurance. Atlas should decline because no source supports it.
5. Open the **Trust center** to show the audit trail, then run the **Evaluation lab**.
6. Open **Business impact** and challenge the assumptions live rather than presenting an invented savings percentage.

## Evaluation philosophy

The included evaluation set tests five distinct behaviors:

- Can retrieval find the expected policy?
- Does the extractive answer contain required policy terms?
- Does an authorized persona receive confidential evidence?
- Does an unauthorized persona abstain without leaking that evidence?
- Does the system abstain on an out-of-domain question?

Run locally:

```powershell
pytest
ruff check .
python -m scripts.run_evaluation
```

The current suite is deliberately small and transparent. Production expansion should include curated gold answers, citation-entailment review, multilingual cases, adversarial uploads, policy-version conflicts, OCR quality, and latency/cost slices.

## Business case

Atlas does not hard-code a headline such as “80% faster.” The Business Impact page calculates a scenario from visible inputs:

```text
annual hours recovered = employees × searches/week × working weeks × adoption
                         × (baseline minutes − Atlas minutes) / 60
productivity value     = annual hours recovered × loaded hourly cost
```

With the default fictional scenario—500 employees, four searches per week, 12 minutes falling to three, 60% adoption, and 48 working weeks—the modeled opportunity is **8,640 hours recovered annually**. That is a hypothesis to validate through a pilot, not a measured result.

Suggested pilot KPIs:

- Median time from question to accepted answer
- Citation correctness and completeness
- Retrieval hit rate on a reviewed question set
- Correct abstention rate
- Weekly active users and repeat usage
- Escalations avoided or support tickets deflected
- Cost per accepted answer
- Percentage of unanswered questions converted into new knowledge assets

## Security and production gaps

This repository demonstrates the control points; it is not a production security claim. Before real deployment, add:

- Enterprise identity through OIDC/SAML and group synchronization
- Policy enforcement from an authoritative authorization service
- Encrypted object storage, managed secrets, key rotation, and tenant isolation
- Malware scanning and OCR isolation for uploads
- Data-loss-prevention classifiers appropriate to the operating countries
- Signed document lineage, retention schedules, deletion workflows, and legal holds
- Network egress controls and a reviewed model-provider agreement
- Human review for high-impact policy, legal, financial, or safety decisions
- Load testing, observability, backup/restore, and disaster recovery

OpenAI states that API data is not used for training by default and documents endpoint-specific retention behavior; organizations should verify the latest controls and eligibility directly in the [official data-controls guide](https://developers.openai.com/api/docs/guides/your-data).

## Repository map

```text
atlas/                    Core Python application services
  chunking.py             Page-preserving chunk creation and scans
  embeddings.py           Local and OpenAI embedding providers
  retrieval.py            Hybrid ranking and access enforcement
  generation.py           Extractive and OpenAI grounded answers
  registry.py             SQLite governance and audit records
  evaluation.py           Repeatable product-quality checks
app.py                    Streamlit product interface
sample_data/              Fictional policies and evaluation cases
scripts/                  Demo seeding and sample-PDF generation
tests/                    Security, authorization, and grounding tests
docs/                     Original product imagery and screenshots
```

## Roadmap

- OCR and table-aware parsing for scanned policies and financial reports
- Document supersession and side-by-side policy comparison
- Cross-encoder reranking and citation-entailment evaluation
- Real enterprise identity and policy-as-code authorization
- Background ingestion queue with per-document status and retry
- Knowledge-gap dashboard that clusters unanswered questions
- Multilingual retrieval with language-specific evaluation sets

## License

MIT. The included organization, policies, people, and business figures are fictional. The hero image was generated specifically for this project and contains no third-party brand assets.
