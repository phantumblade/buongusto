# Design

**Harbour.** Flat, geometric and sunny, like a print on a café wall: a few solid shapes on warm paper, for people stopping by for a coffee near the sea. Chosen on 2026-12-28.

## Colours
| Role | Value | From |
|---|---|---|
| Background | `#F1E4C8` | [1], the paper (66% of the poster) |
| Text, borders, primary shapes | `#17324D` | [1], the hull and main sail (21%) |
| Secondary shapes, surfaces | `#7FA9A3` | [1], the small sail and middle waves (8%) |
| Accent, decoration only | `#E2693F` | [1], the sun (5%) |
| Accent as text or link | `#A83D22` | [1], the sun darkened by me so it can be read; own choice |
| Muted text | `#44627A` | the navy lightened toward the paper; own choice |

Contrast, measured:
- Navy `#17324D` on paper: 10.4:1, any text.
- Muted `#44627A` on paper: 5.1:1, any text.
- Dark orange `#A83D22` on paper: 5.0:1, any text. Paper on it: 5.0:1, so it can also be a filled button.
- Navy on teal `#7FA9A3`: 5.1:1, any text. A teal surface takes navy text, never paper text (2.1:1).
- Sun orange `#E2693F`: never text. Paper on it is 2.6:1 and navy on it 4.0:1 (headings 24px and up only). Keep it for one round shape per screen, like the sun.

Proportions follow the poster: paper dominates, navy carries the weight, teal supports, orange is a small spot. On any screen, roughly 2/3 paper, 1/5 navy, the rest teal, orange at 5% or less.

## Type
The poster has no lettering, so the type is not from the reference.

| Use | Family, weight | Size, line, tracking | From |
|---|---|---|---|
| Display (h1, h2) | Jost, 600 | 56/60px h1 on desktop, 40/44px on phone; h2 32/38px; tracking -0.01em | own choice: geometric, round like the sun and waves. SIL OFL, Google Fonts |
| Text | Jost, 400 | 18/28px body, 15/22px small; tracking 0 | own choice, one family keeps it as plain as the poster |
| Labels, hours, prices | Jost, 500, uppercase | 13/16px, tracking 0.08em | own choice |

Text is navy, muted text `#44627A`. No italics, no extra families.

## Layout
- One large flat paper field per section, with one figure in it: a heading block or a single illustration. Nothing competes with it. · [1]
- Generous side margins: 10% of the width, minimum 24px on phone. The boat sits about 10% from the edges. · [1]
- A wave band closes the page (the footer): rows of half-circles touching each other, alternating navy and teal, a paper gap between rows about 1/4 of the wave height. Waves 80px wide on desktop, 48px on phone. · [1]
- One orange circle at most per screen, set off-centre in the top right, partly away from the text. · [1]
- Shapes never touch: a paper gap of 16-20px between elements, like the gap between sails and hull. · [1]
- Spacing steps: 4, 8, 16, 24, 40, 64, 104px. Sections 104px apart on desktop, 64px on phone. · own choice
- Content width at most 1120px; text columns at most 64 characters. · own choice
- On phone: single column, the circle shrinks and moves behind the heading top right, the wave band stays with smaller waves. · own choice

## Components
- Shared: flat fill, no shadows, no gradients, no outlines except focus. Corners are either square (blocks, cards, inputs) or fully round (pills, circles): nothing in between. Controls 48px tall. Focus: 3px navy ring with a 3px paper gap. Hover: fill swaps navy ↔ dark orange `#A83D22`. Disabled: teal fill, navy text at 60%. · [1] for the shapes, own choice for the states
- Button: always `components/ui/button.tsx`, never a plain `<button>`.
- Button look: pill, navy fill, paper text, Jost 500 16px. Secondary: teal fill, navy text. · own choice
- Link: navy, 2px underline in dark orange, offset 4px. · own choice
- Card (menu items): teal surface, square corners, no border, 24px padding. Price in the label style. · own choice

## Motion
The poster is still, so all motion is own choice and kept to the minimum.
- Hover and press on controls: colour only, 150ms ease-out.
- Wave band: may drift sideways one wave width every 12s, linear, rows opposite. Stops entirely with `prefers-reduced-motion`.
- The circle, headings and text do not move. No entrance animations, no parallax.

## Avoid
- Gradients, shadows, glass, glows, textures: the reference is flat solid colour.
- Medium rounded corners (8-16px): they make it look like a default UI kit.
- More than one orange element per screen, and orange text in the light shade.
- Photos in boxes with rounded corners and shadows; if photos are used, full-bleed or square.
- Pure white `#FFFFFF` or pure black: the paper and the navy replace them.
- Copying the boat itself as a logo or hero image.

## References
1. *Harbour*, Ada Verri, https://example.com/harbour. Taken: palette and its proportions, flat geometric shapes, square-or-round corners, paper gaps between shapes, the wave band, the off-centre circle. Left: the sailboat drawing and the poster artwork itself, which are not used in the site.
