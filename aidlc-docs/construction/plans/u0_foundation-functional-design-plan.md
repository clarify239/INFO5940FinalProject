# U0 Foundation functional design plan

## Status

Construction resumed at the user's request on December 12, 2026. The user requested continuation of U0 after the answers were drafted. The technical choices are now developed into functional-design artifacts for review. This is not approval of that design or any code. No application code has been generated.

## Context and boundaries

U0 establishes shared data types, settings, the model-client interface, a scripted fake, storage interfaces, shared contract tests, processing and job interfaces only and project setup. It supports the approved units U1 through U5. It does not implement PDF ingestion, production storage, paper cards, classification or the final interface in place of their units.

Sources are the approved requirements, stories, components, component methods, unit definitions, dependency map and story map under aidlc-docs/inception/. The installed v1.0.1 Functional Design rules govern this stage.

## Fixed decisions from Inception

- Python 3.12 and uv
- FastAPI and Jinja2 for a local web app
- Qwen3 8B through local Ollama and its OpenAI-compatible API
- nomic-embed-text for local embeddings and Chroma for the derived index
- SQLite for committed tracker records
- One tracker, 10 papers, 20 PDF pages per paper and 25 MiB uploads
- Scripted fake-model tests and opt-in real-model tests
- Hypothesis under the accepted partial property-based testing extension
- Fixed card pipeline and a comparison agent with read-only tools
- The comparison loop's model-call cap and final-call retry exception
- A committed paper survives a later Markdown export failure
- No accounts, cloud hosting, OCR or automatic paper discovery

These decisions are not being reopened by the questions below.

## Execution checklist

- [x] Read the saved lifecycle state and confirm Inception approval
- [x] Pull origin/main and check for existing application code or Construction work
- [x] Read U0 responsibilities and shared contracts
- [x] Load Functional Design rules and the enabled property-testing rules
- [x] Check runtime availability without changing the laptop environment
- [x] Prepare questions only for unresolved choices affecting this stage
- [x] Draft proposed answers at the user's request
- [x] Record the instruction to continue U0 and distinguish technical drafting choices from unconfirmed human facts
- [x] Record the supplied midpoint feedback and identify the required process corrections
- [x] Analyze technical choices against earlier decisions and identify deferred factual checks
- [ ] Record concrete current owner and reviewer assignments
- [x] Write domain-entities.md for shared types, identifiers and references
- [x] Write business-rules.md for validation and shared invariants
- [x] Write business-logic-model.md for component contracts, errors, fakes and the scaffold
- [x] Document testable properties and meaningful example tests
- [x] Check requirements, stories and component methods for any necessary updates
- [x] Present the functional design for explicit review
- [x] Record approval before creating the U0 code-generation plan

## Questions

The agent has drafted choices and reasons at the user's request. Review or revise them before they become team decisions. Question 1 reflects supplied staff feedback. Questions 2 through 7 are proposals. Facts not established in the conversation remain explicitly unconfirmed.

## Question 1

Did the course staff provide milestone feedback that must change the product or workflow before Construction?

A) No changes are required by staff feedback. Continue from the approved Inception scope.

B) Feedback requires changes. Paste the feedback and identify the affected requirement or artifact.

X) Other. Describe what the team knows and what is still unresolved.

[Answer]: B. Staff feedback requires clearer decisions and named unit owners, not a new product scope. The team earned 147.5 out of 150. Resolve conditional planning choices and ownership explicitly, and check that every new question and approval request receives a recorded response.

## Question 2

How should shared models represent unavailable publication metadata internally?

A) Recommended. Use typed missing values internally and render them as unavailable in the interface and Markdown. For example, a missing year is null rather than a string mixed with numbers.

B) Preserve the literal unavailable string inside every model field, matching the current component sketch exactly.

X) Other. Describe the intended representation.

[Answer]: A. Use typed missing values internally and display unavailable to users. This keeps year comparisons and validation predictable without changing the promised interface behavior. A missing year is null and a known year is an integer. Missing authors and title are also represented explicitly rather than invented.

## Question 3

What source-reference contract should U0 freeze for later chunking and quote checks?

A) Recommended. Each retrievable chunk belongs to one PDF page. Longer pages are split into multiple chunks. This makes citation pages unambiguous and simplifies evidence verification.

B) Allow chunks to span pages and store exact page-to-text spans inside each chunk. Later units must validate a citation against the correct subspan.

X) Other. Describe how a citation maps back to page text.

[Answer]: A. Keep each retrievable chunk within one PDF page and split long pages into smaller chunks. This gives every passage a clear page identity and reduces citation mistakes. It does not prevent the model from reading several page-bounded chunks together when it needs surrounding context.

## Question 4

How should the Foundation scaffold behave before the real processing units exist?

A) Recommended. Use scripted fakes only in tests and explicitly labeled developer fixtures. The normal app must never present synthetic cards as live model results. Incomplete processing reports that the relevant unit is not implemented.

B) Also offer a clearly labeled developer demonstration mode with synthetic cards. Keep it separate from the normal app and do not use it as the final live-model demo.

X) Other. Describe the desired scaffold behavior.

[Answer]: A. Use scripted fakes only in tests and explicitly labeled developer fixtures. Normal uploads must use the real local model once the processing units are implemented. Before that, the scaffold reports incomplete functionality rather than fabricating results. The final demo must show actual LLM work.

## Question 5

What is available on the laptop that will run the real model and final demo?

A) Ollama and the required models are already installed. Include the laptop RAM and the result of ollama list if available.

B) They are not installed yet. Keep the planned local models and prepare installation steps during U0 Code Generation. Include the laptop RAM if known.

X) Other. Describe the available hardware or environment constraints.

[Answer]: X. Demo-laptop installation and RAM are not yet confirmed. The agent runtime currently exposes Python 3.14.3, and uv and ollama were not found on PATH. These observations do not establish what is installed on the team's laptops. Proposed action is to prepare Python 3.12, uv and Ollama setup during U0 Code Generation, then verify the actual demo environment before model-dependent units are accepted. Do not invent RAM or mark the local models ready without checking.

## Question 6

What will provide the real evaluation papers and independent manual labels?

A) The team already has a collection. Give its research question and the file location or paper links. State whether manual labels have been prepared before seeing model outputs.

B) The team has not selected papers yet. Prepare a small open-access candidate collection and labeling template for team review. The team will establish manual labels before model evaluation.

X) Other. Describe what is available and how it will be reviewed.

[Answer]: X. No real-paper collection or manual-label file location has been supplied in this conversation. Proposed action is to prepare a small open-access candidate collection and labeling template for team review, unless the team provides its existing collection. Start with the vision's example question about social media and adolescent mental health as a proposed topic, not a confirmed selection. Freeze upload order and obtain two independent human label sets before viewing model evaluation results. Do not substitute model-generated labels for manual labels.

## Question 7

Who will own and review each unit and the evaluation collection during Construction?

The midpoint feedback specifically identified unassigned owners and conditional planning answers. Give actual current assignments or ask for a concrete proposal to review. Do not claim a past assignment or meeting that did not occur.

The current README lists Nicole Lin, Monisha Bommu, Claire Cheng, Amber Wang and Tianran Song. The old four-person assumptions are historical and will not be silently rewritten as if the team always had five members.

A) The team has decided. Fill in the table below with an owner and a different reviewer for each unit. For the evaluation collection, the reviewer is the second independent labeler.

B) The team needs an assignment proposal. Ask the agent to propose a specific distribution for these five members, then explicitly review or change it before it is recorded as the team's decision.

X) Other. Provide the current roster and concrete assignments or constraints that must be resolved.

[Answer]: B. The table below is a concrete proposed allocation for review, not a claim that the team has already agreed. Give each of the five long-lived units one owner and use a different reviewer. U0 is shared foundation work with Nicole as the proposed driver. Evaluation-paper ownership is separate from running the evaluation so expected labels are not selected to match model outputs.

| Work | Proposed owner | Proposed reviewer |
|---|---|---|
| U0 Foundation | Nicole Lin as driver with shared team review | Claire Cheng |
| U1 PDF and Retrieval | Monisha Bommu | Tianran Song |
| U2 Paper Cards | Claire Cheng | Nicole Lin |
| U3 Comparison | Nicole Lin | Amber Wang |
| U4 Summaries and Integration | Amber Wang | Claire Cheng |
| U5 Interface and Persistence | Tianran Song | Monisha Bommu |
| Evaluation paper collection and manual labels | Monisha Bommu | Claire Cheng as second independent labeler |

These names are proposals only. Workload and availability have not been confirmed. U0 has no independent long-term owner because its components hand over to U1 through U5 as already designed. Once assignments are approved or corrected, update the active unit table and state while preserving the earlier planning history in the audit. Review leads help the whole team make approvals and do not replace shared team decisions.

## Proposed technical defaults for review

- Model-output schemas are separate from application-computed verification flags and saved identifiers. The model cannot mark its own quote verified or make a record committed.
- Stable references survive JSON round trips. NEW denotes the incoming paper until a validated commit assigns its saved identity.
- Shared validation rejects unknown fields and impossible label combinations rather than silently discarding them.
- Fake model scripts are explicit per step and fail when exhausted.
- Store contract tests distinguish committed records, pending jobs and not-relevant records.
- Production code has no silent fallback to the fake client.
- Package dependencies and setup commands will be verified against primary documentation and installed versions during code planning and implementation.
- U0 setup may download packages and local model weights. Paper processing must remain local after setup.

These are design proposals. They will be formalized only after the answers are reviewed and the functional design is approved.

## Testable properties to carry into design

| Area | Proposed verification |
|---|---|
| Shared models | Valid model records survive JSON serialization and reconstruction without losing fields or source references |
| Label shape | New-angle, addition, redundant and not-relevant variants enforce their own required and forbidden fields |
| References | PDF pages are positive and point to an available page when checked against an uploaded document |
| Fake client | Script consumption is deterministic and exhaustion is visible |
| Store contract | Uncommitted and not-relevant records never leak into comparison results |
| Settings | Invalid configuration is rejected with an actionable message rather than ignored |

PBT-02, PBT-03, PBT-07, PBT-08 and PBT-09 remain applicable under partial mode. Hypothesis generator design, shrinking and reproducibility will be specified in the design and implemented during code generation. No tests have run yet.

## Frontend scope

U0 has only a truthful scaffold page and dependency wiring. The actual forms, citations, polling and user journeys belong to U5. Its detailed frontend design will not be silently substituted by this scaffold.

## Gate and next action

After all answers are supplied, generate the three U0 functional-design artifacts and review them. Do not generate application code until the functional design and the separate code-generation plan have been explicitly approved. After U0 implementation is tested and approved, proceed to the next unit in the same workflow.

## Design drafting decision record

The user asked to finish U0. The agent used Q2 A, Q3 A and Q4 A as the basis for a reviewable design, while retaining Q5 and Q6 as explicit factual unknowns and Q7 as proposed assignments. No separate team approval of the named allocation or hardware readiness was inferred. The ownership task remains open. Functional-design approval is the next gate.

## December 12 review clarifications synchronized

The user requested five specific refinements after reviewing the Google Doc. The local design now specifies a six-attempt comparison loop plus up to three final tool-free attempts, explicit coverage and upload-limit counting, paper-scoped chunk identity, SQLite-gated visibility with U5 recovery responsibilities, and an interface-only U0 processing boundary. Model settings remain provisional and require actual laptop measurement.

The functional-design artifact approval remains pending. This synchronization request is not recorded as approval of the whole design or of a code-generation plan. Ownership and hardware facts remain unconfirmed.

## Revised artifact approval

The user responded Alright continue after the revised design was synchronized and the explicit approval gate was presented. Functional design is approved. Code-generation planning may proceed. Human owner assignments and runtime readiness remain factual follow-ups, not implicit approvals.
