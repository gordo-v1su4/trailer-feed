<script lang="ts">
  import { page } from '$app/state';
  import Bars from '$lib/portfolio/Bars.svelte';
  import Screen from '$lib/portfolio/Screen.svelte';
  import { lockTitle, tuneOnView } from '$lib/portfolio/motion';
  import { channelsOf, KINDS, kindLabel, modelOf, monthYear, site, type Channel } from '$lib/portfolio/site';
  import { plural, studio } from '$lib/ui/studio.svelte';
  import { mediaQuery } from '$lib/viewport.svelte';

  const desktop = mediaQuery('(min-width: 861px)');
  const channels = $derived(channelsOf(studio.projects));
  /** One shelf per kind, newest first, like a streaming home page. */
  const shelves = $derived(
    KINDS.map((k) => ({ ...k, channels: channels.filter((c) => c.kind === k.kind).reverse() }))
      .filter((s) => s.channels.length)
      .filter((s) => !page.url.searchParams.get('on') || s.kind === page.url.searchParams.get('on')),
  );

  // The stage shows the tuned channel. Hovering a card tunes it; swiping the stage flips channels.
  let tunedId = $state<string | null>(null);
  const tuned = $derived(channels.find((c) => c.project.runId === tunedId) ?? channels.at(-1));
  let muted = $state(true);
  let tuneTimer: ReturnType<typeof setTimeout> | undefined;
  let pending: string | null = null;

  /** Only real pointer movement tunes, so cards scrolling under a still cursor do not. */
  function tuneTo(channel: Channel, delay = 140) {
    if (pending === channel.project.runId) return;
    clearTimeout(tuneTimer);
    pending = channel.project.runId;
    tuneTimer = setTimeout(() => (tunedId = channel.project.runId), delay);
  }

  function flip(direction: number) {
    if (channels.length < 2 || !tuned) return;
    const at = channels.indexOf(tuned);
    const next = channels[(at + direction + channels.length) % channels.length];
    clearTimeout(tuneTimer);
    pending = next.project.runId;
    tunedId = next.project.runId;
  }

  let swipe: { x: number; y: number } | null = null;
  function swipeEnd(event: PointerEvent) {
    if (!swipe) return;
    const dx = event.clientX - swipe.x;
    const dy = event.clientY - swipe.y;
    swipe = null;
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.4) flip(dx < 0 ? 1 : -1);
  }

  function scrollShelf(button: EventTarget | null, direction: number) {
    const row = (button as HTMLElement | null)?.closest('.shelf')?.querySelector<HTMLElement>('.cards');
    row?.scrollBy({ left: direction * row.clientWidth * 0.85, behavior: 'smooth' });
  }

  function lock(node: HTMLElement) {
    lockTitle(node, 0.1);
  }
</script>

<svelte:head>
  <title>Trailer Feed: AI-directed trailers, commercials and ideas</title>
  <link rel="canonical" href={site.url + '/'} />
  <meta property="og:title" content="Trailer Feed" />
  <meta property="og:description" content={site.description} />
</svelte:head>

{#snippet copy(channel: Channel)}
  {#key channel.project.runId}
    <h2 class="stage-title display" use:lock>{channel.project.title}</h2>
  {/key}
  <p class="stage-meta osd" data-kind={channel.kind}>
    <span class="kind"><span class="swatch"></span>{kindLabel(channel.kind)}</span>
    <span>CH {channel.code}</span>
    <span>{plural(channel.project.takes.length, 'take')}</span>
    <span>{monthYear(channel.project.created)}</span>
  </p>
  {#if channel.logline}<p class="stage-logline">{channel.logline}</p>{/if}
  <div class="stage-actions">
    <a class="cta solid" data-kind={channel.kind} href={`/work/${channel.project.runId}`}>More info <span class="arrow" aria-hidden="true">→</span></a>
    <button type="button" class="cta" data-kind={channel.kind} aria-pressed={!muted} onclick={() => (muted = !muted)}>
      {muted ? 'Sound on' : 'Sound off'}
    </button>
  </div>
{/snippet}

{#if !studio.loaded}
  <section class="tuning" aria-live="polite">
    <div class="tuning-bars"><Bars /></div>
    <h1 class="statement">{site.statement}</h1>
    <p class="osd muted">Tuning in</p>
  </section>
{:else if !tuned}
  <section class="tuning">
    <div class="tuning-bars"><Bars /></div>
    <h1 class="statement">{site.statement}</h1>
    <p class="muted">Nothing on air yet.</p>
  </section>
{:else}
  <section class="stage" aria-label="On air">
    <div
      class="stage-screen"
      role="group"
      aria-label="On air. Swipe left or right to change channel."
      onpointerdown={(e) => (swipe = { x: e.clientX, y: e.clientY })}
      onpointerup={swipeEnd}
      onpointercancel={() => (swipe = null)}
    >
      <Screen
        src={tuned.take?.artifact.media_url}
        poster={tuned.poster}
        label={`${tuned.project.title}, ${kindLabel(tuned.kind)}`}
        kind={tuned.kind}
        {muted}
        scrim={desktop.matches}
        eager
      >
        {#if desktop.matches}<div class="stage-copy">{@render copy(tuned)}</div>{/if}
      </Screen>
      {#if channels.length > 1}
        <div class="dial" aria-hidden="true">
          {#each channels as c (c.project.runId)}<span class:on={c === tuned} data-kind={c.kind}></span>{/each}
        </div>
      {/if}
    </div>
    {#if !desktop.matches}<div class="stage-copy">{@render copy(tuned)}</div>{/if}
  </section>

  <section class="guide" id="guide" aria-labelledby="guide-title">
    <div class="guide-head">
      <h1 class="statement">{site.statement}</h1>
      <h2 id="guide-title" class="osd muted">Programme guide</h2>
    </div>

    {#each shelves as shelf (shelf.kind)}
      <section class="shelf" data-kind={shelf.kind} aria-labelledby={`shelf-${shelf.kind}`}>
        <div class="shelf-head">
          <h3 id={`shelf-${shelf.kind}`} class="shelf-title">
            <span class="swatch"></span>{shelf.plural}<span class="n osd">{shelf.channels.length}</span>
          </h3>
          {#if shelf.channels.length > 1}
            <div class="shelf-nav">
              <button type="button" aria-label={`Scroll ${shelf.plural} back`} onclick={(e) => scrollShelf(e.currentTarget, -1)}>‹</button>
              <button type="button" aria-label={`Scroll ${shelf.plural} forward`} onclick={(e) => scrollShelf(e.currentTarget, 1)}>›</button>
            </div>
          {/if}
        </div>
        <ol class="cards" use:tuneOnView>
          {#each shelf.channels as channel (channel.project.runId)}
            <li data-reveal>
              <a
                class="card"
                class:on={tuned.project.runId === channel.project.runId}
                href={`/work/${channel.project.runId}`}
                onpointermove={(e) => e.pointerType === 'mouse' && tuneTo(channel)}
                onfocus={() => tuneTo(channel, 0)}
              >
                <span class="thumb">
                  {#if channel.poster}<img src={channel.poster} alt="" loading="lazy" decoding="async" />{/if}
                </span>
                <span class="card-title display">{channel.project.title}</span>
                <span class="card-meta osd muted">
                  <span>CH {channel.code}</span>
                  <span>{plural(channel.project.takes.length, 'take')}</span>
                  {#if modelOf(channel)}<span>{modelOf(channel)}</span>{/if}
                </span>
              </a>
            </li>
          {/each}
        </ol>
      </section>
    {/each}
  </section>
{/if}

<style>
  .statement {
    margin: 0;
    font-size: var(--t-l);
    font-weight: 400;
    line-height: 1.15;
    letter-spacing: -0.015em;
    max-width: 24ch;
    text-wrap: balance;
  }

  /* Loading: the test card holds while the catalog comes in. */
  .tuning {
    min-height: 100svh;
    display: grid;
    align-content: center;
    gap: 20px;
    padding: var(--header) var(--gutter) 40px;
  }
  .tuning-bars {
    display: flex;
    width: min(100%, 520px);
    aspect-ratio: 16 / 6;
    border-radius: var(--radius);
    overflow: hidden;
  }

  /* ---------- Stage ---------- */
  .stage {
    padding-top: calc(var(--header) + var(--safe-t));
  }
  .stage-screen {
    position: relative;
    height: min(56.25vw, calc(100svh - var(--header) - 40px));
    min-height: 420px;
    touch-action: pan-y;
  }
  .stage-copy {
    display: grid;
    gap: 14px;
    padding: clamp(20px, 3vw, 44px) var(--gutter) clamp(36px, 4vw, 56px);
    max-width: 66rem;
  }
  .stage-title {
    font-size: var(--t-mega);
    filter: drop-shadow(0 2px 18px rgba(0, 0, 0, 0.55));
    transform-origin: 0 100%;
  }
  .stage-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5em 1.4em;
    margin: 0;
  }
  .stage-meta .kind {
    display: inline-flex;
    align-items: center;
    gap: 0.6em;
  }
  .stage-logline {
    margin: 0;
    max-width: 40rem;
    font-size: var(--t-m);
    line-height: 1.4;
    text-shadow: 0 1px 12px rgba(0, 0, 0, 0.6);
  }
  .stage-actions {
    display: flex;
    gap: 10px;
    margin-top: 4px;
  }
  /* Channel dial: one thin bar per channel, the tuned one lit in its kind colour. */
  .dial {
    position: absolute;
    right: var(--gutter);
    bottom: 18px;
    display: flex;
    gap: 4px;
    pointer-events: none;
  }
  .dial span {
    width: 14px;
    height: 3px;
    border-radius: 2px;
    background: rgba(214, 210, 200, 0.28);
    transition: background-color 0.4s, width 0.5s cubic-bezier(0.16, 1, 0.3, 1);
  }
  .dial span.on {
    width: 28px;
    background: var(--k);
  }

  /* ---------- Shelves ---------- */
  .guide {
    padding: clamp(40px, 6vw, 88px) 0 clamp(64px, 8vw, 112px);
  }
  .guide-head {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    justify-content: space-between;
    gap: 12px 24px;
    padding: 0 var(--gutter) clamp(20px, 3vw, 36px);
  }
  .guide-head h2 {
    margin: 0;
    font-weight: 500;
  }
  .shelf {
    padding-bottom: clamp(28px, 4vw, 48px);
  }
  .shelf-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 var(--gutter) 12px;
  }
  .shelf-title {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 0;
    font-size: var(--t-m);
    font-weight: 600;
    letter-spacing: -0.01em;
  }
  .shelf-title .n {
    color: var(--muted);
  }
  .shelf-nav {
    display: flex;
    gap: 2px;
  }
  .shelf-nav button {
    width: 40px;
    height: 36px;
    border: 0;
    border-radius: var(--radius);
    background: transparent;
    color: var(--muted);
    font-size: 1.5rem;
    line-height: 1;
    cursor: pointer;
    transition: color 0.3s, background-color 0.3s, translate 0.4s cubic-bezier(0.16, 1, 0.3, 1);
  }
  .shelf-nav button:hover,
  .shelf-nav button:focus-visible {
    color: var(--ink);
    background: var(--raised);
  }
  .shelf-nav button:first-child:hover {
    translate: -2px 0;
  }
  .shelf-nav button:last-child:hover {
    translate: 2px 0;
  }
  .cards {
    display: flex;
    gap: clamp(10px, 1.2vw, 16px);
    margin: 0;
    padding: 6px var(--gutter) 14px;
    list-style: none;
    overflow-x: auto;
    scroll-snap-type: x mandatory;
    scroll-padding-inline: var(--gutter);
    scrollbar-width: none;
    overscroll-behavior-x: contain;
  }
  .cards::-webkit-scrollbar {
    display: none;
  }
  .cards li {
    flex: 0 0 clamp(240px, 23vw, 380px);
    scroll-snap-align: start;
  }
  .card {
    display: grid;
    gap: 8px;
    text-decoration: none;
  }
  .thumb {
    position: relative;
    display: block;
    aspect-ratio: 16 / 9;
    border-radius: var(--radius);
    overflow: hidden;
    background: #000;
    transition: translate 0.45s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.45s;
  }
  .thumb img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    opacity: 0.78;
    transition: opacity 0.4s, scale 0.8s cubic-bezier(0.16, 1, 0.3, 1);
  }
  /* Kind colour: a thin bar along the bottom edge, fading out to the right. */
  .thumb::before {
    content: '';
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 1;
    height: 3px;
    background: linear-gradient(90deg, var(--k), transparent);
    transform: scaleX(0.25);
    transform-origin: 0 50%;
    transition: transform 0.55s cubic-bezier(0.16, 1, 0.3, 1);
  }
  /* Selected: a hairline edge lit from the top left, and a soft lift. */
  .thumb::after {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: inherit;
    padding: 1px;
    background: linear-gradient(135deg, rgba(255, 246, 228, 0.95) 0%, rgba(255, 246, 228, 0.35) 30%, rgba(255, 246, 228, 0.04) 62%, rgba(255, 246, 228, 0.18) 100%);
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    -webkit-mask-composite: xor;
    mask-composite: exclude;
    opacity: 0;
    transition: opacity 0.35s;
    pointer-events: none;
  }
  .card:hover .thumb,
  .card:focus-visible .thumb,
  .card.on .thumb {
    translate: 0 -3px;
    box-shadow: 0 14px 28px -10px rgba(0, 0, 0, 0.95), 0 3px 8px rgba(0, 0, 0, 0.5);
  }
  .card:hover .thumb img,
  .card:focus-visible .thumb img,
  .card.on .thumb img {
    opacity: 1;
    scale: 1.04;
  }
  .card:hover .thumb::before,
  .card:focus-visible .thumb::before,
  .card.on .thumb::before {
    transform: scaleX(1);
  }
  .card:hover .thumb::after,
  .card:focus-visible .thumb::after,
  .card.on .thumb::after {
    opacity: 1;
  }
  .card:focus-visible {
    outline: none;
  }
  .card:focus-visible .thumb {
    outline: 2px solid var(--ink);
    outline-offset: 3px;
  }
  .card-title {
    font-size: clamp(1.4rem, 0.9rem + 1vw, 2rem);
    opacity: 0.82;
    transition: opacity 0.35s;
  }
  .card:hover .card-title,
  .card.on .card-title {
    opacity: 1;
  }
  .card-meta {
    display: flex;
    gap: 1.1em;
    margin-top: -2px;
  }

  /* ---------- Phone ---------- */
  @media (max-width: 860px) {
    .stage-screen {
      height: auto;
      min-height: 0;
      aspect-ratio: 16 / 9;
    }
    .dial {
      bottom: 10px;
    }
    .stage-copy {
      gap: 10px;
      padding: 14px var(--gutter) 0;
    }
    .stage-title {
      font-size: clamp(2.2rem, 11vw, 3.4rem);
    }
    .stage-logline {
      font-size: var(--t-s);
      text-shadow: none;
      color: var(--muted);
      display: -webkit-box;
      -webkit-line-clamp: 2;
      line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }
    .stage-actions .cta {
      min-height: 36px;
    }
    .guide {
      padding-top: 32px;
    }
    .statement {
      font-size: 1.15rem;
      max-width: 30ch;
    }
    .shelf-nav {
      display: none;
    }
    .shelf-title {
      font-size: 1.05rem;
    }
    .cards li {
      flex-basis: 58vw;
    }
    .card-title {
      font-size: 1.3rem;
    }
    .card-meta {
      font-size: 10px;
    }
  }
</style>
