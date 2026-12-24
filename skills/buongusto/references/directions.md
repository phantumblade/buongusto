# Directions and references

- [Propose a direction](#propose-a-direction)
- [Study a reference](#study-a-reference)
- [Card template](#card-template)
- [Open UI](#open-ui)

## Propose a direction

For "I want to make a footer", "give me ideas for the landing page", "restyle this".

1. `taste profile` shows what the user tends to like. Use it to rule things out, not to repeat one look forever.
2. **Widen the request**: designers write little, mostly in English. Footer → `footer bottom sitemap newsletter "big type" wordmark`; pricing → `pricing paywall plans membership checkout`; onboarding → `onboarding welcome splash intro`.
3. `taste find <need>` for components, then `taste search <words> --media --limit 40` for the rest of the likes.
4. **Words are not enough.** Many likes say "new exploration" and carry a video. Look at the pictures of nearby results and of `taste untagged`, and tag what you see ([sources.md](sources.md#tags)).
5. Choose 4-8 strong samples **from different designers**, so that the result is not a copy of one person.
6. Study each one (below) and save a card. A result marked `✎ has a card` was studied before: read it with `taste card <id>`.
7. Propose **2-3 directions**. For each one:
   - the references it stands on, @designer and link;
   - concrete choices: structure, type scale, colours, movement with measured values;
   - what keeps it from being generic.

Wait for the choice before building. If the agent has design skills, hand the chosen direction to them.

## Study a reference

Read it as the person who has to rebuild it, not as the person describing it.

- Images: `taste media <id>`, then open the files and look.
- Video: `taste frames <id>` gives key frames and a contact sheet. To measure movement: `taste frames <id> --mode fps --fps 24 --start S --duration D` on the part that matters.
- If it points to a site or a repository, open it and try it.

What to extract:
- **Structure**: grid, alignment, what dominates and by how much, recurring spacing as ratios, likely behaviour on a phone.
- **Type**: family or genre, ratios between levels, weight, tracking, case.
- **Colour**: 3-5 values sampled from the image, the role of each, contrast.
- **Movement**: what triggers it, what moves, what stays anchored, how it ends. Duration = frames ÷ fps. Fast at the start is ease-out; an overshoot is a spring. Say when a value is a guess.
- **The detail that makes it theirs**: what a template version would lack.
- **Take / leave**: principles can be taken. Logos, brand, illustrations and text stay with their author.

## Card template

Save with `taste card <id> --file card.md`:

```markdown
# <short title>, @handle
Link: <url> · Kind: <footer/nav/…> · Media: <photo/video, length>
## Structure
## Type
## Colour
## Movement
## The detail that makes it theirs
## Take / leave
```

## Open UI

[Open UI](https://openui.lol/) ([repository](https://github.com/21ar/open-ui)) is a public gallery of real interactions. It needs no permission and works without the archive. Use it when the user names it, or when a transition, a state change or a gesture needs a concrete example. It adds to the user's likes, it does not replace them.

Search the gallery or the [index of guides](https://github.com/21ar/open-ui/blob/main/guides/index.json), pick at most two examples, read the guide, watch the recording if there is one and cite the direct link. It is inspiration, not a library to install, and the repository declares no licence: do not copy its code or media.
