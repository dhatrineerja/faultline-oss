<script>
	import { onMount } from 'svelte';
	import { listed, add, drop } from './watch.js';
	import { on as accounts } from './account-config.js';
	import { lastSync } from './sync.js';
	export let name;
	let ready = false;
	let kept = false;
	let blocked = false;
	const look = () => (kept = listed(window.localStorage).includes(name));
	onMount(() => (ready = true));
	$: if (ready && name) look();
	function toggle() {
		blocked = !(kept ? drop : add)(window.localStorage, name);
		look();
		if (accounts && lastSync(window.localStorage)) import('./account.js').then((a) => a.sync()).catch(() => {}); // tried again on My packages
	}
</script>

<span class="keep">
	<button type="button" class="fl-btn" class:alt={kept} disabled={!ready} aria-pressed={kept} on:click={toggle}>{kept ? 'In my packages ✓' : 'Add to my packages'}</button>
	{#if kept}<a href="/my/">Open my packages</a>{/if}
	{#if blocked}<span class="fl-note">Your browser does not allow this page to store anything.</span>{/if}
</span>

<style>
	.keep { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 14px; }
	button { border: 0; cursor: pointer; font: inherit; }
</style>
