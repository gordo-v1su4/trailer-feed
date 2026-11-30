<script lang="ts">
  import '$lib/portfolio/site.css';
  import { page } from '$app/state';
  import NoSignal from '$lib/portfolio/NoSignal.svelte';
</script>

<svelte:head><title>No signal · Trailer Feed</title></svelte:head>

<div class="tv">
  {#if page.status === 404}
    <NoSignal />
  {:else}
    <NoSignal heading="The broadcast dropped" detail={page.error?.message ?? 'Something went wrong on our side. Try the guide again.'} />
  {/if}
</div>
