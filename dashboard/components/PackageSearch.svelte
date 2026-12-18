<script>
	import { onMount } from 'svelte';
	import { prepare, rank, searchTerms } from './search.js';
	export let data = [];
	let query = '';
	onMount(() => {
		query = new URLSearchParams(window.location.search).get('q') || '';
	});

	$: catalogue = prepare(Array.from(data));
	$: terms = searchTerms(query);
	$: results = rank(catalogue, query);
</script>

<input class="fl-search" type="search" bind:value={query} placeholder="What do you need? e.g. http client, pdf, date parsing" aria-label="Search packages" />

{#if !terms.length}
	<p class="fl-note">Try a task or a name. Results are ordered by how well they match, then by health and how widely they are used.</p>
{:else if !results.length}
	<p class="fl-note">Nothing among the tracked packages matches those words. Try different ones, or fewer.</p>
{:else}
	<p class="fl-note">{results.length} {results.length === 1 ? 'match' : 'matches'}{results.length > 20 ? ', showing the best 20' : ''}.</p>
	<ul class="fl-results">
		{#each results.slice(0, 20) as r}
			<li>
				<div class="top">
					<a href={'/packages/' + r.package + '/'}>{r.package}</a>
					<span>{r.score == null ? 'no score' : Number(r.score).toFixed(1)}</span>
				</div>
				{#if r.summary}<p>{r.summary}</p>{/if}
				<div class="tags">
					{#each r.why as w}<span class="fl-tag">{w}</span>{/each}
					{#each r.but as b}<span class="fl-tag low">{b}</span>{/each}
				</div>
			</li>
		{/each}
	</ul>
{/if}
