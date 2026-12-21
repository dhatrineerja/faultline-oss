<script>
	import { onMount } from 'svelte';
	import { prepare, rank, hybrid, searchTerms } from './search.js';
	export let data = [];
	let query = '';
	// meaning-based search: 'off' until asked for, then 'loading', 'ready' or 'failed'
	let smart = 'off';
	let percent = 0;
	let engine = null;
	let queryVector = null;
	let embedding = false;
	onMount(() => {
		query = new URLSearchParams(window.location.search).get('q') || '';
	});

	$: catalogue = prepare(Array.from(data));
	$: terms = searchTerms(query);
	$: results = smart === 'ready' && queryVector ? hybrid(catalogue, query, engine.index, queryVector.vector) : rank(catalogue, query);
	// results for a stale query vector would mislead, so only use it while it belongs to this query
	$: if (queryVector && queryVector.text !== query.trim()) queryVector = null;
	$: if (smart === 'ready' && terms.length && !queryVector) embedQuery(query.trim());

	let timer;
	function embedQuery(text) {
		clearTimeout(timer);
		timer = setTimeout(async () => {
			embedding = true;
			try {
				const vector = await engine.embed(text);
				if (text === query.trim()) queryVector = { text, vector };
			} catch {
				smart = 'failed';
			}
			embedding = false;
		}, 250);
	}

	async function turnOn() {
		smart = 'loading';
		try {
			const { loadSemantic } = await import('./semantic.js');
			engine = await loadSemantic((p) => (percent = p));
			smart = 'ready';
		} catch {
			smart = 'failed';
		}
	}
</script>

<input class="fl-search" type="search" bind:value={query} placeholder="What do you need? e.g. http client, pdf, date parsing" aria-label="Search packages" />

<div class="fl-note fl-smart">
	{#if smart === 'off'}
		<button type="button" on:click={turnOn}>Try smarter search</button>
		Also finds packages by meaning, not only by the words you type. Downloads about 50 MB once (from Hugging Face and jsDelivr), then runs in your browser. What you type is not sent anywhere.
	{:else if smart === 'loading'}
		Loading smarter search{percent ? ' (' + percent + '%)' : ''}. The first time is the slowest.
	{:else if smart === 'ready'}
		Smarter search is on: results combine word matches and packages close in meaning.{embedding ? ' Thinking…' : ''}
	{:else}
		Smarter search could not load, so the normal word search is being used.
	{/if}
</div>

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
