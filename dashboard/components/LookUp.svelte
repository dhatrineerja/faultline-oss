<script>
	// The look-up box. The list of names is fetched the first time someone uses it.
	import { goto } from '$app/navigation';
	import { suggest } from './site.js';
	export let big = false;
	let typed = '';
	let names = null;
	let open = false;
	let at = -1;
	let box;

	async function load() {
		open = true;
		if (names) return;
		names = [];
		try {
			names = await (await fetch('/search/names.json')).json();
		} catch {
			names = null; // tried again at the next use
		}
	}
	$: found = suggest(names ?? [], typed);
	$: typed, (at = -1);
	function go(name) {
		open = false;
		typed = '';
		box?.blur();
		goto('/packages/' + name + '/');
	}
	function enter() {
		const first = found[Math.max(at, 0)];
		if (first) go(first);
		else if (typed.trim()) goto('/search/?q=' + encodeURIComponent(typed.trim()));
	}
	function keys(e) {
		if (e.key === 'ArrowDown') at = Math.min(at + 1, found.length - 1);
		else if (e.key === 'ArrowUp') at = Math.max(at - 1, -1);
		else if (e.key === 'Escape') open = false;
		else return;
		e.preventDefault();
	}
	const id = big ? 'look-big' : 'look';
</script>

<form class:big on:submit|preventDefault={enter} on:focusout={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) open = false; }}>
	<input bind:this={box} bind:value={typed} on:focus={load} on:input={load} on:keydown={keys} type="search" placeholder="Look up a package" aria-label="Look up a package" autocomplete="off" role="combobox" aria-expanded={open && found.length > 0} aria-controls={id} aria-activedescendant={at >= 0 ? id + at : undefined} />
	{#if open && typed.trim()}
		<ul {id} role="listbox">
			{#each found as name, i}
				<li role="option" id={id + i} aria-selected={i === at}><button type="button" tabindex="-1" on:mousedown|preventDefault={() => go(name)}>{name}</button></li>
			{:else}
				{#if names?.length}<li class="none">Not one of the 2,000 we track. Press Enter to search by need.</li>{/if}
			{/each}
		</ul>
	{/if}
</form>

<style>
	form { position: relative; width: 210px; }
	form.big { width: min(100%, 480px); margin: 18px 0; }
	input { width: 100%; padding: 8px 16px; border: 1.5px solid var(--fl-line); border-radius: 999px; background: #fffdf5; color: var(--fl-ink); font: inherit; font-size: 15px; }
	.big input { padding: 13px 20px; font-size: 17px; }
	input:focus { outline: none; border-color: var(--fl-blue); }
	ul { position: absolute; z-index: 20; top: calc(100% + 6px); left: 0; min-width: 100%; width: max-content; max-width: 320px; margin: 0; padding: 6px; list-style: none; background: #fffdf5; border: 1px solid var(--fl-line); border-radius: 12px; box-shadow: 0 8px 24px rgb(58 42 27 / 14%); }
	li { margin: 0; }
	li button { width: 100%; padding: 8px 12px; border: 0; border-radius: 8px; background: none; font: inherit; font-size: 15px; text-align: left; color: var(--fl-ink); cursor: pointer; }
	li button:hover, li[aria-selected='true'] button { background: var(--fl-butter); }
	.none { padding: 8px 12px; font-size: 14px; color: var(--fl-muted); max-width: 280px; }
	@media (max-width: 640px) { form:not(.big) { width: 100%; } }
</style>
