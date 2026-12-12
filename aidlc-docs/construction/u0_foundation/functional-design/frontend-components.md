# U0 Foundation frontend scaffold

## Review status

This describes only the Foundation page. U5 owns the actual research tracker interface. No production interface feature is declared complete by this scaffold.

## Component structure

| Element | Input | Behavior |
|---|---|---|
| Foundation page | Application title and current implementation stage | Explains that the research workflow is not implemented yet |
| Setup guidance | Safe nonsecret configuration summary | Describes the local model requirement without exposing environment contents |
| Unavailable response | Explicit incomplete-feature error | Returns an actionable message rather than a synthetic successful upload |

## State and interactions

No upload form, tracker creation flow, citation interaction or background polling is implemented as a substitute for U5. The scaffold can be viewed without contacting Ollama. Model and storage dependencies are injected through the app factory, and no private paper data is needed to load the page.

The Foundation route is GET /. If a processing endpoint is exposed for a scaffold integration test, it must return service unavailable until its real dependencies exist. The completed U5 route will replace that boundary using the already approved API contract.

## Rendering rules

Use Jinja2 with autoescaping enabled. The scaffold must not render model output as trusted HTML. No client-side application framework is needed. Final page layout and interaction details will be decided in U5.

## Verification

- The page loads with a temporary test configuration and does not call the model.
- No synthetic card is shown as a live result.
- Unimplemented operations do not create a paper or alter the tracker.
- Injected test dependencies cannot silently become production defaults.

## Functional-design approval

Approved by the user's response Alright continue on December 12, 2026 after the five review clarifications were synchronized. Earlier proposed-status wording describes the drafting history. This approves the design, not a code-generation plan, generated code, hardware readiness, evaluation results or human ownership assignments.

## Foundation route verification

The GET / only scope includes disabling automatic API documentation routes in the Foundation app. Unknown tracker and processing routes return 404 and perform no work. This keeps the implemented route inventory consistent with the approved scaffold scope.
