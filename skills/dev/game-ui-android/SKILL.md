---
name: game-ui-android
description:
  Rules for game UI copy, player-facing writing, layout and visual craft in a touch-first mobile game
  (Android, Jetpack Compose). Use when adding, changing or reviewing a screen, card, dialog, row, button,
  label or any player-facing string, or when the person asks for a game UI or copy review. Not for game rules
  or balance, art assets or the store listing. Project specifics (theme, formatter, glossary, specs) come from
  the repo.
---

# Game UI on a phone

Adapted from [game-ui-discipline](https://github.com/dethrandir/game-ui-discipline) (MIT, see the notice at
the end): its rules for diegetic, scannable game UI, rewritten for a touch-only mobile game. Hover tooltips,
keyboard ergonomics and PC strategy layouts are dropped; touch, TalkBack, font scale and translation are
added.

A player scans a phone screen in a second: icons, numbers, bars and buttons. Every extra sentence on a main
screen is friction. Explanations live in one-time tip dialogs and in detail cards, not in rows.

Builds and phone checks follow [android-dev-slim](../../testing/android-dev-slim/SKILL.md), and the Kotlin
follows [code-design](../../lang/code-design/SKILL.md). Use both alongside this one whenever you change a
screen.

## Modes

- **Build or change:** apply every rule to the UI you add or touch.
- **Review:** if the request does not say, ask first whether to review only the changed screens or every
  screen. Then list each finding as `file:line`, `Before -> After`, and the rule number. Edit nothing until
  asked.

## Direction

Before applying the rules, find the project's own sources and use them rather than a new style:

- its theme (colours, looks, materials),
- its spacing tokens,
- its number formatter and the player's number style,
- the spec or doc that says what each screen shows,
- its glossary of game terms, and any words the project forbids.

The project's own stated principles outrank every rule below. If the project has none of these, pick one theme
file, one spacing scale and one formatter, and use them everywhere.

## Words

1. **A game, not an app dashboard.** One warm tone on every screen. No database or form words (`Submit`,
   `Status: Idle`, `Configure`, `N/A`). Platform words players look for stay under their usual names.
2. **No internals on screen.** Ticks, ids, internal track names, class names, decision numbers, version
   strings and log fields belong in code, logs and a developer screen, never in the player's UI.
3. **No explainer sentences in rows or panels.** If a row needs a sentence to be understood, redesign the row
   or move the explanation to a tip dialog or a card. Never repeat a tab's title inside it.
4. **One exact word.** No `A / B`, `A & B` or `A | B` labels and no over-qualified names. Use the project's
   glossary terms, and never the words it forbids.
5. **Specific verbs.** Name the action (`Open`, `Buy`, `Start a new season`), not `OK` or `Confirm`. Confirm
   only what cannot be undone, with one short line of consequence.
6. **No empty-state lines.** Hide what is absent or zero (`0 visitors`, `No plays left`, `Boost: off`).
   Collapse an empty section or show one direct action instead.

## Sentences

Most text here is a label, a button or one line; tips and detail cards are the only prose. These follow the
composition rules of Strunk's _The Elements of Style_ (1918), plus what game text needs that Strunk does not
cover.

- **W1. Active and direct.** Say who does what: `Flowers pay dew while you are away`, not
  `Dew is paid while away`.
- **W2. Say what is, not what is not.** `Opens after 2 resets`, not `Not available until 2 resets`.
- **W3. Concrete.** Name the thing, the number and the effect: `Night phlox +5% dew`, not `Improves a flower`.
- **W4. Cut every word that does no work.** `Buy` not `Buy now`, `Back` not `Go back`; no `simply`, `just`,
  `currently`, `please note`.
- **W5. Keep related words together, and end on the word that matters.** `Away pay: 2 h 15 min`, with the
  reward last; a tip ends on what the player gains.
- **W6. Translatable.** One whole sentence per string resource, never pieces joined in code; numbers and names
  go in as placeholders (`%1$s`); counts use plural resources; no idioms, puns or wordplay a translator cannot
  carry. Leave room: German and Portuguese run about 30% longer, so a label that just fits in English will
  not.
- **W7. Spoken as well as seen.** A `contentDescription` reads as a short phrase TalkBack can say
  (`Dew, 3.4 million`), not a symbol or an abbreviation.
- **W8. Same thing, same words.** Reuse the wording an existing string already uses for the same idea; search
  the strings file before writing a new one.

## Information

7. **Three layers on a phone.** Header: the few values needed at a glance. Rows: values, bars, prices and one
   effect each. Detail: a tap or long-press opens the card or dialog with breakdowns and facts. There is no
   hover.
8. **Icons with values, never icons alone.** Repeated metrics may use an icon beside the value, but every icon
   has a `contentDescription` for TalkBack, and a new icon is named in words the first time a player meets it
   (its tip). A lone icon a newcomer cannot read does not belong.
9. **State on the control.** Locked, pending and affordable show on the button itself (a shared look, a badge,
   a label change), not in a helper line below it.
10. **A locked control still answers.** Tapping something not yet usable answers at once with one short reason
    (what it waits for and how much), shown briefly near the finger. Never a permanent line in the row.

## Numbers

11. **One format, steady digits, meaningful colours.** Every number goes through the project's formatter and
    the player's number style; never build one by hand. Values that change every tick use tabular digits
    (`fontFeatureSettings = "tnum"`) so they do not wobble. Colour by meaning, the same on every screen: what
    the player gains in one colour, what it costs in another; "under 1%", never "0%".

## Layout and craft

12. **Fits every phone.** Check both supported widths at font scale 1.0 and 1.3: no clipped or cut text, long
    names wrap or ellipsize on purpose. Nothing covers the navigation bar or the scene's content. Touch
    targets are at least 48 dp.
13. **Layers, not boxes in boxes.** Separate groups with two or three tonal steps from the theme, spacing and
    soft shadows, not a border inside a border.
14. **One focal point per card.** Each card leads with its main value or action, with muted labels and bright
    values after it.
15. **Belongs to the game's world.** Use the theme's colours and materials; frame art so it sits in the UI
    rather than pasted on.
16. **Spacing from the tokens.** Use the project's spacing tokens and align rows; never a one-off dp value for
    spacing.
17. **Tappable looks tappable.** Buttons show pressed and not-yet states; read-only values never look like
    buttons. Back closes the open dialog or view. No `->`, `|` or `:` as decoration.

## Before finishing

1. Did I follow the project's theme, spacing tokens, formatter and owning spec rather than a new style?
2. Does any string show an internal name, id or number meant for developers?
3. Is there an explainer sentence in a row or panel that belongs in a tip or card?
4. Does every repeated icon have a value beside it and a `contentDescription`?
5. Is every locked or pending state on the control, and does a tap on it answer with a reason?
6. Any slash-hedged label, a forbidden word, or a generic `OK`?
7. Any line stating that something is zero, empty or off?
8. Do ticking numbers use tabular digits and the shared format and colours?
9. Does it fit both widths at font scale 1.3, with 48 dp targets and nothing covering the navigation bar?
10. Is every new string a whole-sentence string resource, with placeholders and plurals, and room to grow 30%?
11. Is each sentence active, positive and concrete, with no word that does no work (W1-W5)?
12. Does the same idea use the same words as the strings already in the project?

If a helper-text slot is empty after this, leave it empty.

## Licence notice

W1-W8 are our own wording; Strunk's 1918 text is in the public domain and nothing is copied from other
packagings of it. Rules 1-17 are adapted from game-ui-discipline by Bekir Efe Öztürk, used under the MIT
License:

> Copyright (c) 2026 Bekir Efe Öztürk
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
> documentation files (the "Software"), to deal in the Software without restriction, including without
> limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of
> the Software, and to permit persons to whom the Software is furnished to do so, subject to the following
> conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial
> portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT
> LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO
> EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN
> AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE
> OR OTHER DEALINGS IN THE SOFTWARE.
