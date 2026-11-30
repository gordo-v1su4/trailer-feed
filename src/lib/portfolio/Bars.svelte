<script lang="ts">
  /** SMPTE 75% colour bars: the channel's mark and test card. */
  let { class: className = '' }: { class?: string } = $props();
  const bars = ['gray', 'yellow', 'cyan', 'green', 'magenta', 'red', 'blue'];
</script>

<span class="bars {className}" aria-hidden="true">
  {#each bars as bar (bar)}<span style="background: var(--bar-{bar})"></span>{/each}
</span>

<style>
  .bars {
    display: inline-flex;
    width: 100%;
    height: 100%;
  }
  .bars span {
    flex: 1;
  }
</style>
