# Sources: connect, update, tag

- [Set up](#set-up)
- [The panel](#the-panel)
- [Update](#update)
- [GitHub stars](#github-stars)
- [X likes](#x-likes)
- [Pinterest boards](#pinterest-boards)
- [Threads saved posts](#threads-saved-posts)
- [Any other source](#any-other-source)
- [Tags](#tags)

## Set up

`taste setup --home <folder>` chooses where the archive lives (default `~/.buongusto`). It can grow with videos: suggest an external disk if the user has one. Settings and permissions are in `~/.config/buongusto/config.json`, stated preferences in `preferences.md` beside it.

Ask before connecting each source, then `taste allow <source>`. Until then the script refuses to import from it.

## The panel

`taste` without a command opens a page in the terminal where the user sees each source, where its material came from and how old it is, can connect, update or disconnect it with one key, and can search everything saved with `f`. It is for them: you get the same page printed once, `taste sources` tells you more.

- `taste command` lets them open it by writing `buongusto`. It adds one small file, `~/.local/bin/buongusto`, so offer it and wait for a yes; `taste command --remove` deletes it. On macOS and Linux only.
- From the panel they can connect GitHub, public Pinterest boards and X's official archive. For Instagram, Threads and recent X likes it gives them a sentence to tell you: that sentence is their yes to that source, follow its section below.
- What they connect alone arrives without tags. When they ask to tag it, see [Tags](#tags).

## Update

`taste update` does alone what can be done alone: it reads the new GitHub stars, rebuilds the index of component pages and reads the connected Pinterest boards again. Then it lists the other connected sources with the days since they were last read, because those need a browser where the user is signed in.

1. Check the tags it guessed for new stars, as below.
2. Tell the user in a few lines what is new and which sources are getting old. Offer to read those; do not start by yourself.
3. For each yes, follow that source's section and stop at the first likes already saved. Nothing new? Import an empty list `[]`, so that the date is right.

## GitHub stars

Needs `gh`, signed in by the user (`gh auth login`).

1. `taste github` reads new stars and guesses which ones are component libraries. Check the list it prints and fix wrong tags: `taste tag gh:owner/repo --tags component-library,react,motion`. The platform tag (`react`, `vue`, `compose`, `swiftui`, `react-native`, `flutter`) decides where its components are offered.
2. `taste libs` (also run by `taste update`) rebuilds the index of component pages from each library's sitemap, or from its source files. `--lib owner/repo` does one. If a site is down it keeps the old index; `--force` overrides that when a library really shrank.

More than a month since the last index? Offer to refresh it.

## X likes

Two ways. Tell the user about both and let them choose.

**Official archive**, the safest and the only complete one. The user asks X for it (Settings → Your account → Download an archive of your data), then: `taste import-x-archive <folder>/data/like.js`. It has text and links; `taste media <id>` fetches pictures later.

**From the page**, for recent likes. X's terms restrict automated collection, so say it plainly and let the user decide. It needs a browser you can drive where **the user** has signed in.
1. Open `https://x.com/i/history/likes`. If a sign-in page appears, ask the user to sign in. Never type credentials.
2. Run `scripts/collect_x.js` in the page, then `window.__known = new Set(<output of taste known-x 80>)`.
3. Repeat `await window.__run(30000)`: about 15 new likes each time. Stop when `hitKnown > 0`, when `stale` stays high, or at 300 likes in a session.
4. Export 65 at a time with `JSON.stringify(window.__export(0,65))`, write each block to a temporary JSON file, then `taste import-x <file>`.

If X shows a warning or a challenge, stop and tell the user.

## Pinterest boards

Public boards need no sign-in: the script reads only what Pinterest itself hands out for each one, its embed data and its feed.

1. Ask for the address of the board (open it, copy the address). If Pinterest is not connected yet, giving the link to connect it is the yes: `taste allow pinterest`.
2. `taste pinterest <address> [<address>…]` saves the pins and remembers the boards. `taste pinterest` alone, or `taste update`, reads them again; known pins are never saved twice.
3. Most pins have no text. Tag them, as below: `taste contact --source pinterest`.

Tell the user what it cannot do:
- without signing in Pinterest gives **the newest 50 or so pins** and a few older ones; the command says how many the board holds in all. A pin whose own address Pinterest does not give opens its picture. A small board on one subject is covered whole; for a big one, suggest gathering the favourites in a board of their own;
- a secret board cannot be read. Do not suggest making it public just for this: use the way below;
- when Pinterest refuses or asks to sign in, stop. Do not look for a way around it.

## Threads saved posts

Saved posts are visible only to the user, so there is no way without their account. Threads' terms restrict automated collection: say it plainly and let the user decide. The other way is their own export ("download your information"), then [Any other source](#any-other-source).

**From the page.** It needs a browser you can drive where **the user** has already signed in. Ask which browser that is before asking them to sign in anywhere else: connecting the one they use every day avoids the password altogether.
1. `taste allow threads` after their yes. Open `https://www.threads.com/saved`. If a sign-in page appears, stop and ask the user to sign in. Never type credentials.
2. Run `scripts/collect_threads.js` in the page, then `window.__known = new Set(<output of taste known threads>)`.
3. Repeat `await window.__run(30000)` until `done` is true; `why` says the reason. It stops after five posts already saved, at the end of the page, or at 100 posts.
4. Read them with `JSON.stringify(window.__export(0,30))`, then 30-60 and so on. Leave out what is not a reference, above all other people's personal posts. What you leave out comes back at every update: leave it out again.
5. Tag now, while the page is open. Pictures are not exported, because their addresses stop working: `await window.__show('<id>')` brings a post back on screen, then take a screenshot. Add `"tags": "…"` to each post, as in [Tags](#tags).
6. Write the list to a temporary JSON file, then `taste import <file> --source threads`. Close the tab you opened.

These posts have a link and tags but no picture in the archive, so contact sheets show them empty. Do not fetch the pictures from the public pages one by one: Threads soon answers with a sign-in page.

If Threads shows a warning or a challenge, stop and tell the user.

## Any other source

Instagram saves, secret or whole Pinterest boards, Dribbble, Are.na, bookmarks. Prefer the service's own export ("download your information"). Otherwise read the page the user has open, at reading pace, with the same limits as X.

Write a JSON list, only `url` is required, then `taste import <file> --source instagram`:

```json
[{"url": "https://…", "author": "Ann", "handle": "@ann", "text": "…", "images": ["https://…"],
  "video": true, "poster": "https://…", "links": [], "tags": "footer,big-type", "created": "2026-01-31"}]
```

One link the user hands over needs no connection: `taste add <url> --note "…" --tags …`.

## Tags

Tags make posts without text findable. Keep one vocabulary, in English, lowercase:

- **component**: footer, navbar, tabbar, dock, hero, card, pricing, paywall, onboarding, toggle, button, tooltip, sidebar, accordion, sheet, toast, input, slider, carousel, chart, dashboard, chat, player, widget, icon, logo, typeface, typography, brand-identity, poster, deck, illustration, mascot, character, 3d, landing, portfolio, app-screen, component, component-library, design-system;
- **style**: big-type, monochrome, colorful, gradient, glass, neumorphic, editorial, minimal, grid-lines, technical-drawing, hud, ascii, pixel, isometric, photo-led, dark;
- **medium and platform**: web, ios, swiftui, android, compose, material, react, vue, react-native, flutter, macos, motion, interaction, sound, shader;
- **resource**: ai-skill, ai-ui, anti-slop, resource-list, tool, app, product-design;
- **non-design** for news, games and fan art, which component searches leave out and `stile` still finds. Add the subject too (`space`, `cats`, `cars`): it is how a theme is found; **unclear** when you cannot tell.

In bulk:
1. `taste contact --limit 200` makes numbered sheets of untagged likes, 16 per image, and a `legend.json`;
2. look at the sheets;
3. `taste tag-batch 1=footer,big-type 2=poster …`, with the numbers on the sheets. No file to write.
