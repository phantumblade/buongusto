# Directions and references

- [Propose a direction](#propose-a-direction)
- [The style of a theme](#the-style-of-a-theme)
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
   - what keeps it from being generic;
   - if it stands on one work, say so and what you would change ([why](design-file.md#one-work-is-not-enough)).

Wait for the choice before building. Then write it down as rules in the project's `DESIGN.md` ([design-file.md](design-file.md)), so the next page follows it too. If the agent has design skills, hand them the chosen direction and that file.

## The style of a theme

For "stile copertine", "what drawing style do I like?", "the look of the posters I saved". The theme can be anything the user saved, fan art included. The answer describes **what they like about it**, not what the theme usually looks like.

1. **Gather.** `taste contact --about <words> --limit 48` makes numbered sheets of every saved picture on the theme and a `legend.json` with the links. Widen the words, in English and in the user's language: copertine di dischi → `album cover copertina disco vinyl record sleeve`. It matches loosely, so leave out what is off the theme. Without Pillow, `taste search <words> --media --everything`, then `taste media <id>`.
2. **Look.** Open every sheet, then 5-8 of the strongest at full size with `taste media <id>`, from different authors when they are known. Never describe a style from titles, tags or what you know of the theme: a picture you did not open does not count.
3. **Compare** line, shadow, colour (values sampled from the file), pose and framing, texture. Then split what you see in two: what belongs to the genre, true of any cover or poster, and what comes back in **this** user's choices. The second is the answer.
4. **Answer** with the traits, then up to three directions, your pick first. For each direction: the references it stands on, concrete choices, what keeps it from being generic.

Four things are always said:
- **The proof**: beside each trait and direction, the pictures it comes from, with their links.
- **The basis**: how many pictures you looked at, out of how many found. For a Pinterest board add that only the newest 50 or so pins and a few older ones can be read: it is not the whole board.
- **What is weak**: a direction or a trait that stands on one picture or one author is marked as such. Pins rarely name their author: say that you cannot tell how many hands are behind them, and do not guess names.
- **When there is no style**: fewer than 5 pictures on the theme is too little, so say it, show what there is and offer to connect or save more. Pictures that do not go together are two or three separate tastes: name them, do not average them.

End by asking if they recognise themselves in it. A style found this way is a reading, not a stated preference: save nothing with `taste prefs` unless they say so.

To make something out of it, take the principles. Characters, drawings and the hand of a single named artist stay with their owners.

## Study a reference

Read it as the person who has to rebuild it, not as the person describing it.

- Images: `taste media <id>`, then open the files and look.
- Video: `taste frames <id>` gives key frames and a contact sheet. To measure movement: `taste frames <id> --mode fps --fps 24 --start S --duration D` on the part that matters.
- If it points to a site or a repository, open it and try it.

What to extract:
- **Structure**: grid, alignment, what dominates and by how much, recurring spacing as ratios, likely behaviour on a phone.
- **Type**: family or genre, ratios between levels, weight, tracking, case.
- **Colour**: 3-5 values sampled from the image (`taste palette <id>`), the role of each, contrast (`taste contrast <hex> <hex>`).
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
