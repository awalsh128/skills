# Doc comment conventions by language

Format and wording for doc comments. `SKILL.md` says what gets a comment; the repo's own style or doc linter
wins over this file. For TypeScript, use the `typescript` skill. For a language not listed here, follow its
official documentation convention.

## Python

Source: https://peps.python.org/pep-0257/

- A `"""triple double quoted"""` docstring is the first statement of a module, class or function.
- A one-line summary ending in a period; for more, add a blank line and then the detail.
- Phrase a function's summary as a command (`Return the path.`, not `Returns the path.`).
- A function's docstring covers arguments, return value, side effects, exceptions raised and call
  restrictions, where they apply. A class's lists its public methods and instance variables.

## Go

Source: https://go.dev/doc/comment

- `//` lines directly above the declaration, with no blank line between. Every exported name has one.
- Complete sentences that name the symbol (`// Quote returns ...`). A package comment starts `Package name`.
- Use "reports whether" for a boolean result.
- Explain exported struct fields in the type's comment or in per-field comments.
- Keep algorithm and other internal details in comments inside the body.

## Rust

Sources: https://doc.rust-lang.org/rustdoc/how-to-write-documentation.html and
https://rust-lang.github.io/rfcs/1574-more-api-documentation-conventions.html

- `///` above an item; `//!` only for crate and module docs. Prefer line comments to block comments.
- A one-line summary in third person (`Returns`, not `Return`), then a blank line and the detail, in Markdown.
- Leave out types the signature already shows.
- Section headings where they apply: `# Examples` (plural), `# Panics`, `# Errors`, `# Safety`.

## Java

Source: https://docs.oracle.com/en/java/javase/21/docs/specs/javadoc/doc-comment-spec.html

- `/** ... */` immediately before the declaration; inside a method body it is ignored.
- The first sentence is a complete, concise summary.
- Block tags (`@param`, `@return`, `@throws`) come after the main description, each starting a line.
- An overriding method inherits missing text, so write only what differs.
