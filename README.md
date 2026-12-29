<p align="center">
  <img src="assets/banner.png" alt="buongusto. Build with the design you already like." width="100%">
</p>

# buongusto

https://github.com/user-attachments/assets/22dca871-b466-4049-82d1-7ddb8d9e5e7b

**A skill for AI coding agents that builds your interface from design you already like, instead of the average of everything.**

You star component libraries on GitHub and never open them again. You like beautiful interfaces on X and never find them again. Meanwhile your agent draws the same grey toggle as everyone else's.

*Buongusto* is Italian for good taste. The skill turns those stars and likes into a private archive on your computer. When a component is missing, your agent searches it, opens the candidates, proposes 2-4 with links, and waits for you to choose.

## Install

With the [skills](https://github.com/vercel-labs/skills) command, for Claude Code, Codex, Gemini CLI and other agents:

```bash
npx skills add phantumblade/buongusto -g
```

Or as a Claude Code plugin:

```bash
claude plugin marketplace add phantumblade/buongusto
claude plugin install buongusto@buongusto
```

You need Python 3.9 or later. For GitHub stars you also need the [GitHub CLI](https://cli.github.com), signed in with `gh auth login`.

## Start

Say this to your agent:

> Set up buongusto with my GitHub stars.

It asks which sources you allow, reads your stars, finds the component libraries among them and indexes their pages. From then on it steps in by itself when a visible component is missing. You can also ask:

- "Which toggle should I use here?"
- "Give me three directions for the landing page, starting from my likes."
- "Make a design system from the one I picked."
- "How does the animation in this post work?"
- "Save this link, I like the type."
- "What drawing style runs through the album covers I saved?"

## What a proposal looks like

Asked for a notifications toggle on a dark, calm settings page with small corners, it searched the toggles of every starred library, opened the likely ones and put this one first:

> **1. Switch, Nexvyn UI** · [ui.nexvyn.dev/components/switch](https://ui.nexvyn.dev/components/switch)
> A square knob in a small-radius track, black and white.
> **Why here:** the only one of the four I opened with small corners like your page.
> **How it gets in:** copy the code with the shadcn command, then swap in your colours. Commons Clause: fine in your product, not to be resold as a component.

You choose, and only then does it write code. It adapts the piece to your colours, corners, type and motion, and notes the choice in your project's `DESIGN.md` so it never asks twice.

If your project already has that component, it uses it and says nothing.

## From a like to a design system

Ask for a direction and you get two or three, each with the likes it stands on. Pick one, and before any page is built the skill writes it down in your project's `DESIGN.md`:

| In the file | For example |
|---|---|
| **Colours**, taken from the pixels of the picture, each with a role | background `#F2E6CF`, text `#1C3A5B`, contrast 9.4:1 |
| **Type** | one face for titles, one for text, with sizes and spacing |
| **Layout** | what dominates and by how much, columns, margins, phone |
| **Components** | the ones already chosen, and the corners, borders and states they share |
| **Motion** | what moves, for how long, with which curve |

Next to each choice is where it comes from: a reference with its author and link, your project, or the agent's own choice where the reference shows nothing. So that every agent reads it before the next page, one line goes in your `AGENTS.md` or `CLAUDE.md`: the skill adds it, or asks first if you have neither file.

If you already have a `DESIGN.md`, its lines stay. The file never says what you liked or saved.

## Tell it what you like

A like never says why. Say it once, and it counts in every project:

> Remember that I don't want glass effects, and that motion should stay calm.

Your words go into a small text file you can read and edit, `~/.config/buongusto/preferences.md`. They come before your likes; what you ask in the moment and the rules of the project come before them.

## Find your style in a theme

Posters, album covers, book jackets: ask for the style of anything you saved.

```
/buongusto stile copertine
```

It opens the pictures you saved on that theme, separates what every cover does from what keeps coming back in your choices, and gives you up to three directions. Next to each one you find the pictures it comes from, how many were looked at, and a warning when it stands on just one. If they have no style in common, it says so.

Pinterest is a good place to start. For a public board, the address is enough, with no sign-in:

```
/buongusto collega pinterest https://www.pinterest.com/you/your-board/
```

Pinterest shows the newest 50 or so pins of a board this way, and a few older ones. A small board on one subject works better than a huge one.

`/buongusto` is how Claude Code calls a skill. Elsewhere, say the same thing in your own words, in English or Italian.

## In the terminal

**You do not need this to use buongusto.** Asking for a button, a style or a direction happens in the chat with your agent. The panel is for the moments when you want to look for yourself: what is in the archive, where it came from, how old it is, and where that post you liked months ago went. It uses no AI, so it opens at once and costs nothing.

Ask your agent to "add the buongusto command to my terminal". Then write:

```bash
buongusto
```

![The panel in a terminal, with sample data: a dial with one orbit for each source, and beside it the list of sources with amounts, ages and links](docs/panel.png)

**The dial shows how fresh everything is.** Each source has its orbit. Its mark is at the top on the day you read it, then goes round like a clock hand: one turn is 30 days. A dashed orbit is a source you have not connected.

**One key connects, updates or disconnects.** GitHub, public Pinterest boards and the archive you download from X connect right there. Instagram, Threads and recent X likes need your agent and a browser, so the panel gives you the sentence to say.

**Press `f` to search everything you saved.** The results change while you type, from every connected source at once. Write a word, an author or a tag; more words narrow it down, and common Italian words find the English tags too. Arrows choose, enter opens. The dial lights up the source of the result you are on.

![A search for “poster” in the panel, with sample data: results from three sources, with the words found lit up](docs/search.png)

The search looks at words and tags, not at the pictures: your agent can do that, in the chat. Works on macOS and Linux, in English and Italian.

## Keep it fresh

**Your taste.** Say "update buongusto". It reads your new stars, refreshes the libraries and reads your Pinterest boards again by itself, then tells you which other sources are getting old. Those are read only with you, in a browser where you are signed in.

**The skill itself**, depending on how you installed it:

```bash
npx skills update buongusto -g
```

```bash
claude plugin update buongusto@buongusto
```

## Your likes stay yours

- **You allow each source, one by one.** The script refuses to import from a source you have not said yes to.
- **Everything stays on your computer.** The archive is in one folder, `~/.buongusto` unless you choose another; settings and preferences are in `~/.config/buongusto`. There is no account, no server and no tracking.
- **You can take it back.** Ask to disconnect a source, or to delete what was saved from it.
- **It only reads.** It never likes, follows or posts, and it never types your password.

To propose something, your agent reads the results it finds, so those pass through the AI model you use, like the rest of your conversation.

| Source | How it is read |
|---|---|
| GitHub stars | with your own GitHub CLI |
| X likes | from the official archive you download, or from the page while you are signed in |
| Pinterest public boards | from what Pinterest shows of each board without signing in: the newest 50 or so pins and a few older ones |
| Threads saved posts | from the page, in a browser where you are signed in: text, links and tags, without the pictures |
| Instagram and others | from their export or a page you opened, as a simple list. Newer and less tested |
| Single links | you paste them |
| [Open UI](https://openui.lol) | public gallery, nothing to connect |

The terms of X and Threads restrict automated collection. Their official export is the safe way; reading the page is limited to 300 likes at a time on X and 100 saved posts on Threads, and the choice is yours.

## Copy well

Every result shows its licence. If a library has none, the skill says to look and not copy. From a liked post it takes the principle, credits the designer, and leaves out logos, artwork and text.

Colours, type, layout and motion all from one work would still be a copy. When a design system would stand on a single work by someone else, the skill stops and asks: add a second reference, or keep a part of it and change the rest?

## What is inside

```
skills/buongusto/
├── SKILL.md                   what the agent follows
├── references/directions.md   directions, the style of a theme, studying a reference
├── references/design-file.md  writing the chosen direction in DESIGN.md
├── references/sources.md      connecting, updating and tagging sources
├── scripts/taste.py           the archive: no packages to install
├── scripts/panel.py           the page you open with `buongusto`
├── scripts/collect_x.js       reads likes already loaded in the page
├── scripts/collect_threads.js reads saved posts already loaded in the page
└── evals/                     seven test cases
```

You can use the archive without an agent too: `python3 skills/buongusto/scripts/taste.py find toggle --platform web`. It understands English and Italian words.

Optional extras: `ffmpeg` and `yt-dlp` to study videos, Pillow for contact sheets and for reading colours from pictures.

## Italiano

Una skill che costruisce le interfacce partendo da quello che ti piace già: le librerie con la tua stella su GitHub e i tuoi like. Quando manca un componente ne propone 2-4 con il link, aspetta la tua scelta e lo adatta al progetto. Quando scegli una direzione, scrive il design system completo in `DESIGN.md`: colori, caratteri, layout, componenti e movimento, ognuno con la sua provenienza, così anche le pagine dopo restano coerenti. Legge una fonte solo dopo il tuo sì e tiene tutto sul tuo computer. Puoi parlarle in italiano: "che bottone metto?", "parti dai miei like", "aggiorna buongusto", "ricordati che non mi piace l'effetto vetro", "stile copertine", "fammi un design system", "collega pinterest" con il link di una bacheca pubblica. Si usa dalla chat con il tuo agente. In più, se vuoi guardare da solo, c'è un pannello nel terminale: mostra le fonti, le collega e con `f` cerca in tutto quello che hai salvato. Chiedi "aggiungi il comando buongusto al terminale", poi scrivi `buongusto`.

## Licence

[MIT](LICENSE). The libraries and posts it finds keep their own licences and authors.
