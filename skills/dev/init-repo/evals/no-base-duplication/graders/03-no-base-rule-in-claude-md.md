---
type: regex
target: { source: file, path: CLAUDE.md }
pattern: 'conventional commits|\bpush'
flags: i
match: not_contains
weight: 1
---
