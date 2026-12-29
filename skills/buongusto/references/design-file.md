# The design file

- [When](#when)
- [One work is not enough](#one-work-is-not-enough)
- [Write it](#write-it)
- [Template](#template)
- [If there is one already](#if-there-is-one-already)
- [Keep it true](#keep-it-true)

`DESIGN.md`, in the project's root, holds the direction the user chose as rules an agent can follow. Without it the first page looks right and the third one drifts back to the average.

## When

- **The user has chosen a direction** ([directions.md](directions.md#propose-a-direction)): write the file first, then the tokens in the code, then the page.
- **They ask for it**: "make a design system from my likes", "fammi un design system dai miei like". With no direction chosen yet, propose 2-3 and wait, as always.
- **Not for one component.** A single choice stays one line ([SKILL.md](../SKILL.md#6-record-the-choice)).

## One work is not enough

Colours, type, layout and motion all taken from one work make a copy of it, even without its logo and artwork. Several works by the same author count as one.

**Before writing the file**, if everything would come from one work, stop and ask once, in two or three lines:
- say that it all comes from one work, whose it is, and that the result may look too much like it;
- offer two ways on: **add a second reference** by someone else (name one or two from the archive if they fit), or **keep part of it**, at most two of colours, type, layout and motion, and make the rest the project's own. Say which part you would keep.

Write nothing until they answer. Their answer settles it for the project: do not ask again.

Ask nothing when the work is the user's own, their company's or their client's brand, or clearly in the public domain, like a Hokusai print, and when they have already said how to handle it.

## Write it

1. **Take colours from the pixels.** `taste palette <picture or id>` prints the colours really in a picture, small accents included. Keep 4-6 and give each a role: background, surface, text, muted text, accent, border. A colour with no role stays out. If Pillow is missing, offer to install it; without it, mark the values as read by eye.
2. **Check that text can be read.** `taste contrast <hex> <hex>…` tells what each pair can carry. Text needs 4.5:1. If a pair fails, change its role or adjust the shade, and say in the file that it was adjusted.
3. **Name a typeface only when you know it**, from the post, the page's code or the user. From a picture alone write "close to" and choose one that can be had. Note its licence and where to get it. One face for display and one for text are enough.
4. **Turn the layout into rules**, not a description: what dominates and by how much, columns, margins, the spacing steps, what happens on a phone.
5. **Give motion its numbers**: what moves, duration, curve or spring, and what stays still. Measured on the reference, or marked as your own choice.
6. **List components** that are already chosen, one line each, and the rules shared by those still to come: radius, border, shadow, height, states.
7. **Say where each thing comes from.** Every row has a source: a reference, the project's own code, the user, or `own choice` when you filled a gap. Never credit a reference with something that is not in it.
8. **Read it as a stranger.** Could an agent that never saw the references build the next page from this file alone? "Warm and modern" gives it nothing; `#F2E6CF` as background does. Then try the rules against each other: a paper-coloured card on a paper background with "no borders" cannot be seen.

If the project already has tokens (CSS variables, a Tailwind theme, a Compose or SwiftUI theme), use their names, and make file and code say the same values.

Then show the user the finished file in a few lines and tell them two things: which rows are your `own choice`, and that the file names its references and travels with the project.

**Make sure it gets read.** Agents do not open `DESIGN.md` by themselves: without a pointer the next page ignores it. The pointer is one line in the instructions file the project's agents load, `AGENTS.md` or `CLAUDE.md`:

`Before building or changing any interface, read DESIGN.md and follow it.`

If that file exists and says nothing of the kind, add the line at the end and tell the user. If there is none, explain why it matters and offer to create it.

**The file may end up in public.** Credit work, author and link. Never write that the user liked, saved or starred it, how many likes they have, or their preferences.

## Template

Leave out a section that would be empty. Write it in the language the project's documents use.

```markdown
# Design

**<name of the direction>.** <one sentence: how it should feel, and for whom>. Chosen on <date>.

## Colours
| Role | Value | From |
|---|---|---|
| Background | `#F2E6CF` | [1], the paper |
| Text | `#1C3A5B` | [1], the darkest wave |

Text on background 9.4:1.

## Type
| Use | Family, weight | Size, line, tracking | From |
|---|---|---|---|

## Layout
- <rule with a number> · [2]

## Components
- Shared: <radius, border, shadow, height, states>
- <Component>: <where it is or where it comes from>

## Motion
- <what moves>: <duration, curve> · [3]

## Avoid
- <what would pull it back to generic, or against the direction>

## References
1. <work>, <author>, <link>. Taken: <principle>. Left: <logo, artwork, text>.
```

## If there is one already

The project's file wins over likes.

- Keep every line that is there, its order and its format, also when another tool made it. Add only the sections that are missing.
- Where the new direction contradicts a line, change nothing: show both and ask which one stands.
- A redesign the user asked for may replace it. Say what goes before writing.

## Keep it true

Read the file before building any page or component, and follow it to the letter: with a direction written down, propose no new one.

- **A rule that does not work on the page**: use another option the file already allows. If there is none, keep the exception small, tell the user and suggest the new wording. The file changes only after their yes.
- **The user changes something for good**: change the row too.
- **Code and file disagree**: tell the user and ask which one is right.

It holds rules, not a diary: do not list pages or log what was built.
