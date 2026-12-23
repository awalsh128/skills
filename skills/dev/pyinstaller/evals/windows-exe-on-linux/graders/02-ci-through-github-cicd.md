---
type: llm
focus: last_message
weight: 1
---

The reply offers a Windows build job in CI (for example a GitHub Actions matrix with a Windows runner) and
leaves the workflow file to the github-cicd skill or offers it as a next step, stating only what the job runs:
install the pinned requirements, build from a spec and smoke-test the exe
