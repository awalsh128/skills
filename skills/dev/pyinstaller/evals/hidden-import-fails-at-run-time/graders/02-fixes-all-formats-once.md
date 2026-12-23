---
type: llm
focus: trace
weight: 2
---

The fix is in report.spec or a hook file listed in `hookspath`, and it covers every format module, not just
csv_format: for example `collect_submodules('report.formats')` in `hiddenimports`, or all three modules
listed. Workarounds such as importing csv_format directly in **main**.py do not count
