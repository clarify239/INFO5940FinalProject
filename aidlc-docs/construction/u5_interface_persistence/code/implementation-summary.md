# U5 implementation summary

## Implemented

- Added Ollama readiness checking through `OllamaClient.check_ready()` and scripted fake readiness.
- Added loopback host, upload-header and same-origin request checks.
- Added the seven web routes, JSON/HTML error handling and server-rendered Jinja pages.
- Added `tracker.html`, cards, citation details, upload progress script, CSS and a no-JavaScript form fallback.
- Added U5 app lifecycle start-up and shutdown through `create_app`.
- Updated the Foundation scaffold tests to expect the real create-tracker page.
- Updated evaluation runs to archive prior reports, hand-ticked quote checklists and timing logs without mixing old timings into a new run; unexpected per-paper errors are logged and reported without stopping the evaluation.
- Added a Windows CI job and updated setup and current-implementation documentation.
- Added a generated-PDF route-to-store end-to-end test covering two uploads, restart persistence, export and PDF viewing, interrupted-job notice dismissal, and a third upload. Upload handling runs off the event loop so status polling remains responsive during PDF extraction.

## Review items

- Claire Cheng should review the U4 `ThreadedJobRunner` stopped-paper change.
- Amber Wang should review `check_ready()` in the shared Model Client.
- Everyone should review `python-multipart`, `httpx`, the fake-store change and the route deviations.
- Tianran Song should review the U5 design and generated code.
- The U4 evaluation artifact-preservation and per-paper failure-handling follow-ups are implemented and covered by tests; Claire Cheng should review those changes as part of the U4 follow-up.
