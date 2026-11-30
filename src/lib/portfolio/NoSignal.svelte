<script lang="ts">
  import Bars from './Bars.svelte';

  let { heading = 'No signal on this channel', detail = 'The address you followed does not carry a broadcast. The guide lists everything on air.' }: { heading?: string; detail?: string } = $props();
</script>

<section class="nosignal">
  <div class="card" aria-hidden="true">
    <Bars />
    <span class="label osd">No signal</span>
  </div>
  <h1 class="display title">{heading}</h1>
  <p class="detail">{detail}</p>
  <a class="cta solid" href="/#guide">Back to the guide <span class="arrow" aria-hidden="true">→</span></a>
</section>

<style>
  .nosignal {
    min-height: 100svh;
    box-sizing: border-box;
    display: grid;
    align-content: center;
    justify-items: start;
    gap: 22px;
    padding: calc(var(--header) + 24px) var(--gutter) 64px;
  }
  .card {
    position: relative;
    display: flex;
    width: min(100%, 720px);
    aspect-ratio: 16 / 9;
  }
  .label {
    position: absolute;
    left: 50%;
    top: 50%;
    translate: -50% -50%;
    padding: 10px 16px;
    background: #000;
    color: var(--ink);
    font-size: var(--t-s);
    animation: blink 1.6s steps(2, jump-none) infinite;
  }
  @keyframes blink {
    50% {
      opacity: 0.35;
    }
  }
  .title {
    font-size: var(--t-xl);
    max-width: 14ch;
  }
  .detail {
    margin: 0;
    max-width: 36rem;
    color: var(--muted);
  }
</style>
