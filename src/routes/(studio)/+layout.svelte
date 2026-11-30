<script lang="ts">
  import TopNav from '$lib/components/TopNav.svelte';

  let { children } = $props();
</script>

<TopNav />
<main class="dc-app-main">
  {@render children?.()}
</main>
