<script lang="ts">
  import '$lib/portfolio/site.css';
  import { afterNavigate, onNavigate } from '$app/navigation';
  import { page } from '$app/state';
  import Bars from '$lib/portfolio/Bars.svelte';
  import { channelIn, channelOut } from '$lib/portfolio/motion';
  import { channelsOf, KINDS, site } from '$lib/portfolio/site';
  import { studio } from '$lib/ui/studio.svelte';

  let { children } = $props();
  let curtain = $state<HTMLElement | null>(null);
  let sentinel = $state<HTMLElement | null>(null);
  let closing = false;
  let scrolled = $state(false);

  const channels = $derived(channelsOf(studio.projects));
  const kinds = $derived(KINDS.filter((k) => channels.some((c) => c.kind === k.kind)));
  const onHome = $derived(page.url.pathname === '/');
  const current = $derived(onHome ? (page.url.searchParams.get('on') ?? 'all') : null);
  const year = new Date().getFullYear();

  /** Category links keep any other settings in the address (e.g. dev ?local). */
  function categoryHref(kind: string | null) {
    const params = new URLSearchParams(onHome ? page.url.search : '');
    if (kind) params.set('on', kind);
    else params.delete('on');
    const query = params.toString();
    return query ? `/?${query}` : '/';
  }

  $effect(() => {
    void studio.ensure();
  });

  // The header turns solid once the page leaves the top (no scroll listener).
  $effect(() => {
    if (!sentinel) return;
    const io = new IntersectionObserver(([entry]) => (scrolled = !entry.isIntersecting));
    io.observe(sentinel);
    return () => io.disconnect();
  });

  onNavigate((nav) => {
    // A new page or a new category is a channel change; same address is not.
    if (!nav.to || nav.from?.url.href === nav.to.url.href) return;
    closing = true;
    return channelOut(curtain);
  });

  afterNavigate(() => {
    if (!closing) return;
    closing = false;
    channelIn(curtain);
  });
</script>

<svelte:head>
  <meta name="description" content={site.description} />
  <meta property="og:site_name" content={site.name} />
  <meta property="og:type" content="website" />
  <meta name="twitter:card" content="summary_large_image" />
</svelte:head>

<div class="tv">
  <div class="sentinel" bind:this={sentinel} aria-hidden="true"></div>
  <a class="skip" href="#content">Skip to content</a>

  <header class="bar" class:scrolled>
    <a class="mark" href="/" aria-label="Trailer Feed, home">
      <span class="mark-bars"><Bars /></span>
      <span class="mark-name">Trailer Feed</span>
    </a>
    <nav aria-label="Categories">
      <a href={categoryHref(null)} aria-current={current === 'all' ? 'page' : undefined}>All</a>
      {#each kinds as k (k.kind)}
        <a href={categoryHref(k.kind)} data-kind={k.kind} aria-current={current === k.kind ? 'page' : undefined}><span class="long">{k.plural}</span><span class="short" aria-hidden="true">{k.plural.split(' ')[0]}</span></a>
      {/each}
    </nav>
    <!-- New work is uploaded in Review Room and published here through its Trailer Feed destination. -->
    <a class="upload" href="https://review.v1su4.dev" target="_blank" rel="noopener">Upload <span aria-hidden="true">↗</span><span class="sr-only"> in Review Room (opens a new tab)</span></a>
  </header>

  <div id="content">
    {@render children?.()}
  </div>

  <footer class="foot">
    <span class="foot-bars"><Bars /></span>
    <span class="meta">© {year} Trailer Feed</span>
  </footer>

  <div class="curtain" bind:this={curtain} aria-hidden="true">
    <div class="sheet" data-sheet></div>
    <div class="line" data-line></div>
  </div>
</div>

<style>
  .tv {
    position: relative;
  }
  .sentinel {
    position: absolute;
    top: 0;
    left: 0;
    width: 1px;
    height: 24px;
    pointer-events: none;
  }
  .skip {
    position: fixed;
    z-index: 100;
    top: 8px;
    left: 8px;
    padding: 10px 14px;
    border-radius: 5px;
    background: var(--raised-2);
    color: var(--ink);
    transform: translateY(-160%);
  }
  .skip:focus-visible {
    transform: none;
  }

  .bar {
    position: fixed;
    z-index: 40;
    inset: 0 0 auto 0;
    height: calc(var(--header) + var(--safe-t));
    /* Same left and right edge as the wall (max 1680px, centred). */
    padding: var(--safe-t) max(var(--gutter), calc((100% - 1680px) / 2 + var(--gutter))) 0;
    display: flex;
    align-items: center;
    gap: clamp(20px, 4vw, 48px);
    background: linear-gradient(180deg, rgba(10, 11, 13, 0.85), rgba(10, 11, 13, 0));
    transition: background-color 0.4s;
  }
  .bar.scrolled {
    background-color: rgba(10, 11, 13, 0.92);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
  }
  .mark {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    min-height: 44px;
    text-decoration: none;
    flex: none;
  }
  .mark-bars {
    display: inline-flex;
    width: 34px;
    height: 20px;
    border-radius: 2px;
    overflow: hidden;
    transition: scale 0.45s cubic-bezier(0.16, 1, 0.3, 1);
    transform-origin: 0 50%;
  }
  .mark:hover .mark-bars,
  .mark:focus-visible .mark-bars {
    scale: 1.2 1;
  }
  .mark-name {
    font-family: var(--f-display);
    font-weight: 400;
    font-size: 1.55rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    line-height: 1;
    color: #d3d6dc;
  }
  nav {
    display: flex;
    gap: 4px;
    overflow-x: auto;
    scrollbar-width: none;
  }
  /* Upload sits apart on the right: the way in for new work (owner sign-in on the form). */
  .upload {
    margin-left: auto;
    display: inline-flex;
    align-items: center;
    height: 32px;
    padding: 0 12px;
    border-radius: 6px;
    font: 500 11px / 1 var(--f-mono);
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--muted);
    text-decoration: none;
    white-space: nowrap;
    transition: color 0.25s, background-color 0.25s;
  }
  .upload:hover,
  .upload:focus-visible {
    color: #e1e4e9;
    background: rgba(201, 204, 210, 0.08);
  }
  nav a {
    position: relative;
    display: inline-flex;
    align-items: center;
    height: 32px;
    padding: 0 12px;
    border-radius: 6px;
    font: 500 11px / 1 var(--f-mono);
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--muted);
    text-decoration: none;
    white-space: nowrap;
    transition: color 0.25s, background-color 0.25s, border-color 0.25s;
  }
  nav a[aria-current='page'] {
    font-weight: 600;
  }
  nav a:hover,
  nav a:focus-visible,
  nav a[aria-current='page'] {
    color: #e1e4e9;
  }

  .foot {
    position: relative;
    z-index: 1;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 28px var(--gutter) calc(28px + var(--safe-b));
    border-top: 1px solid var(--line);
  }
  .foot-bars {
    display: inline-flex;
    width: 28px;
    height: 14px;
    border-radius: 2px;
    overflow: hidden;
  }

  .curtain {
    position: fixed;
    inset: 0;
    z-index: 90;
    pointer-events: none;
    visibility: hidden;
  }
  .sheet {
    position: absolute;
    inset: 0;
    background: var(--curtain);
    transform: scaleY(0);
  }
  .line {
    position: absolute;
    left: 0;
    right: 0;
    top: 50%;
    height: 2px;
    margin-top: -1px;
    background: #d3d6dc;
    box-shadow: 0 0 18px rgba(211, 214, 220, 0.8);
    transform: scaleX(0);
  }

  nav .short {
    display: none;
  }
  @media (max-width: 860px) {
    .mark-name {
      display: none;
    }
    nav .long {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
    }
    nav .short {
      display: inline;
    }
    nav a {
      padding: 0 9px;
    }
    .bar {
      gap: 18px;
    }
  }
</style>
