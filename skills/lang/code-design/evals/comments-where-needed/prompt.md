---
tags: [code-design]
max_turns: 20
timeout_seconds: 480
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
---

add a `Cart` class in shop/cart.py with `add(name, unit_price_cents, quantity)`, `remove(name)` and
`total_cents()`. adding a name that is already in the cart adds to its quantity, and removing a missing name
raises KeyError. The input files are in the working directory.
