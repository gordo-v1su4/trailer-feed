<script lang="ts" module>
  /** The standard player glyphs, drawn with straight lines only (no circles). */
  export type PlayerGlyph = 'play' | 'pause' | 'prev' | 'next' | 'sound' | 'muted' | 'fullscreen' | 'chevron' | 'close';
</script>

<script lang="ts">
  let { name, size = 18 }: { name: PlayerGlyph; size?: number } = $props();
</script>

<svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="square" aria-hidden="true">
  {#if name === 'play'}
    <path d="M7 4.5v15l12-7.5z" fill="currentColor" stroke="none" />
  {:else if name === 'pause'}
    <path d="M7 5h3.2v14H7zM13.8 5H17v14h-3.2z" fill="currentColor" stroke="none" />
  {:else if name === 'prev'}
    <path d="M6 5v14" /><path d="M18.5 5.5v13L9 12z" fill="currentColor" stroke="none" />
  {:else if name === 'next'}
    <path d="M18 5v14" /><path d="M5.5 5.5v13L15 12z" fill="currentColor" stroke="none" />
  {:else if name === 'sound'}
    <path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor" stroke="none" /><path d="M15.5 9.2q1.6 2.8 0 5.6" /><path d="M18.3 6.8q3.2 5.2 0 10.4" />
  {:else if name === 'muted'}
    <path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor" stroke="none" /><path d="M15.5 9.5l5 5M20.5 9.5l-5 5" />
  {:else if name === 'fullscreen'}
    <path d="M4.5 9V4.5H9M15 4.5h4.5V9M19.5 15v4.5H15M9 19.5H4.5V15" />
  {:else if name === 'close'}
    <path d="M6 6l12 12M18 6 6 18" />
  {:else if name === 'chevron'}
    <path d="M6.5 9.5 12 15l5.5-5.5" />
  {/if}
</svg>
