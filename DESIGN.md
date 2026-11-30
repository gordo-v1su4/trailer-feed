# Trailer Feed: design

The public portfolio (`/`, `/work/[id]`, the 404) is designed here. The studio
tools (`/comparisons`, `/prompts`, `/create`, `/sources`) keep their own
interface, noted at the end.

## Brief

- **Subject:** Trailer Feed, a channel of AI-directed trailers, commercials and
  story ideas. Each project keeps every take (v1 to vN), contact sheets and the
  prompt behind each take.
- **Audience:** people who might commission a trailer or a spot, and people
  curious how a piece was directed with Sora and Seedance.
- **Job:** show the work fast, on a phone first, and let anyone dig into how
  each piece got made.
- **Stack:** the existing SvelteKit + Tailwind + bun app (static SPA on
  Vercel). Motion is GSAP only. No Lenis: phones use native scroll snap, which
  smooth scrolling would fight. No WebGL: the videos are the imagery.

## Concepts considered

| | Idea | Anchor | Signature | O / F / Fe / P |
|---|---|---|---|---|
| A. Name (picked) | The site is a broadcast channel: every project is a channel you tune into, the index is a programme guide | It is literally called Trailer *Feed* and its work is trailers and commercials, which are broadcast forms | Tuning: a signal roll sweeps the screen, the picture stretches, then locks | 4 / 5 / 5 / 2 |
| B. Material | The clapperboard: every project is a slate, takes are numbered and the slate snaps between them | Projects really are sequences of numbered takes | Clapper sticks snap shut between takes | 3 / 4 / 4 / 3 |
| C. Process | Dailies: the site is a screening room where yesterday's takes are reviewed | The studio side really is a review tool | Takes play side by side like a review session | 3 / 3 / 3 / 4 |

A wins: it fits the name, it makes commercials feel native (ad breaks are part
of broadcast) and it dictates layout, motion, colour and copy. B's numbered
takes survive as the "Every take" strip on the case page.

## Concept card

```
Idea:        Trailer Feed is a channel. Every project is a channel you tune into.
Metaphor:    Broadcast television, played as a dark, quiet studio monitor.
Signature:   Tuning. Hovering a card (desktop), swiping the hero (phone) or flipping
             takes rolls a signal bar through the picture, the image settles from a
             slight stretch, and pages change by collapsing to a glowing line.
Emotion:     A screening room with the lights down.
Motion verb: Tune in: stretch, roll, lock.
Screenshot:  A full-bleed frame with a condensed, light-to-shadow gradient title.
```

## System (revised with Robert, 2026-11-30)

**Owner rules:** no solid white text, nothing printed over the video, no
circles (handles and markers are thin rectangles), no yellow, nothing "live"
(no ON AIR), dense phone layouts, soft corners rather than hard squares.

**Palette** (`src/lib/portfolio/site.css`): ground `#08080a`, ink `#d6d2c8`
(warm phosphor grey), muted `#8f8b83`, raised key `#1b1a18`. A dimmed
colour-bar set is the only colour: slate, lavender, teal, sage, rose, clay,
indigo. Kinds: **Trailers lavender**, **Commercials teal**, **Ideas rose**.

**Type:** Archivo at 62% width, weight 560, uppercase, for titles: the trailer
title-card cut. Titles are filled with a per-line gradient (warm light at the
cap height falling to shadow at the baseline). Archivo normal width for text,
JetBrains Mono only for small codes.

**Controls:** hardware-panel keys (dark raised fill, hairline edge, tracked
caps); hover and pressed states tint in the kind colour. Player uses standard
icons only (previous take, play/pause, next take, sound, full screen). Seek is
a thin ticked track, the played part fading in from the start to a solid
playhead, with a 4 px rectangular handle.

**Selection:** a hairline edge lit from the top left plus a soft lift shadow,
never a thick outline.

**Radius:** 6 px on cards and keys, 4 px on small controls, 0 on the video.

## Composition

- **Home:** full-bleed hero playing the newest channel (title, legend, logline,
  More info, Sound) over a bottom scrim; a thin channel dial at the corner.
  Below, one shelf per kind (Trailers, Commercials, Ideas), each a horizontal
  row of 16:9 cards. Hover tunes the hero; swipe the hero to flip channels.
- **Show page /work/[id]:** player (pinned on phones) with icon controls and a
  frosted, mostly transparent takes drawer that drops down from the "v7 / 7"
  key. Swipe the picture or use arrow keys to flip takes. Then title, a
  one-line legend (format, take, model, date), logline, contact sheet and the
  next channel. Prompts are not shown.
- **404:** the dimmed bars with "No signal".

## Content and assumptions (replace these)

- Kinds come from each project's server `format`. All six are empty today, so
  `src/lib/portfolio/site.ts` assumes Cold Chain and Feeling This Way are
  **ideas** and the rest are **trailers**. No project is a **commercial** yet;
  the Commercials filter appears once one is.
- Server loglines are empty except Delivery. The loglines for The Last
  Prescription and Neon Afterlife are drafted from their own take prompts.
  Bloodrush, Cold Chain and Feeling This Way show none.
- No public contact address, so the footer has none.

---

# Studio media direction (the tools behind `/comparisons`)

## Work carousel

- The dashboard carousel represents one project per slide. Switching projects must preserve the same key-art and detail-panel footprint so the page does not jump vertically.
- Key art and media thumbnails use a **16:9** frame. Images and videos crop with `object-fit: cover`; generated media should be preferred over placeholder art.
- The empty key-art state uses the same sans-serif interface type as the `Answers collected` status and project copy, with restrained uppercase tracking only for the label.
- Long project titles stay on one line in the carousel heading and truncate with an ellipsis. Full creative briefs and long summaries remain in the comparison table rather than expanding the dashboard card.
- Actions are compact: the comparison-table link is primary, while version browsing stays secondary and opens the project media viewer.

## Responsive behavior

- Desktop uses a stable 390px workstage height with a wide 16:9 key-art region and a fixed-width detail panel.
- Mobile stacks the key art above a detail panel, keeps the key-art ratio at 16:9, and uses touch-sized carousel controls without introducing page-wide horizontal overflow.
- The latest media feed may scroll horizontally on mobile; each item remains a 16:9 preview.

## Navigation

Sources and Techniques are intentionally hidden from the shared navigation for now. Their routes and data remain available for a later workspace release.
