<script>
	import { onMount } from 'svelte';
	import { group, lookup, movingNow } from './switches.js';
	export let data = [];
	let typed = '';
	let all = false;
	onMount(() => (typed = new URLSearchParams(window.location.search).get('from') ?? ''));

	$: groups = group(Array.from(data));
	$: found = lookup(groups, typed);
	$: now = movingNow(groups);
	$: next = new Map([...now].reverse().map((m) => [m.from, m.name]));
	$: shown = typed.trim() ? found.slice(0, 20) : all ? groups : groups.slice(0, 12);
	const pypi = (name) => 'https://pypi.org/project/' + name + '/';
	const page = (name) => '/packages/' + name + '/';
</script>

<input class="fl-search" type="search" bind:value={typed} placeholder="A package you want to leave, such as pyqt5" aria-label="A package you want to leave" />

{#if typed.trim() && !found.length}
	<p>No clear pattern for "{typed.trim()}". Either few projects have dropped it, or they did not agree on one replacement. That is not a problem with the package.</p>
{/if}

{#if !typed.trim() && now.length}
	<h2>Moving right now</h2>
	<p class="fl-note">Most of these switches happened in the last 12 months.</p>
	<ul class="now">
		{#each now.slice(0, 12) as m}
			<li><button type="button" on:click={() => (typed = m.from)}><span>{m.from} → <b>{m.name}</b></span><span class="n">{m.recent}</span></button></li>
		{/each}
	</ul>
	<p class="fl-note">The number is how many publishers made the switch in that time.</p>
	<h2>The biggest switches of the last five years</h2>
{/if}

<ul class="fl-results">
	{#each shown as g (g.package)}
		<li>
			<div class="top">
				<a href={g.known ? page(g.package) : pypi(g.package)}>{g.package}</a>
				<span class="fl-note">dropped by {g.dropped_by} publishers</span>
			</div>
			<ul class="to">
				{#each g.to as t}
					<li>
						<a href={t.tracked ? page(t.name) : pypi(t.name)}>{t.name}</a>
						<span class="track" aria-hidden="true"><span style:width={(100 * t.publishers) / g.dropped_by + '%'}></span></span>
						<span class="n">{t.publishers}</span>
						<p>
							{t.recent} in the last year{t.back >= 0.2 * t.publishers ? `, ${t.back} went the other way` : ''}{t.score == null ? '' : ` · health ${t.score.toFixed(0)}`}{t.tracked ? '' : ' · not checked by Faultline'}
							{#if next.has(t.name)}<span class="fl-tag low">many now move on to {next.get(t.name)}</span>{/if}
							{#if t.caution}<span class="fl-tag low">{t.caution}</span>{/if}
						</p>
					</li>
				{/each}
			</ul>
		</li>
	{/each}
</ul>
{#if !typed.trim() && !all && groups.length > 12}
	<button class="fl-btn alt" type="button" on:click={() => (all = true)}>Show all {groups.length}</button>
{/if}

<style>
	.now { list-style: none; padding: 0; margin: 14px 0; max-width: none; display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 10px; }
	.now li { margin: 0; }
	.now button { width: 100%; display: flex; justify-content: space-between; gap: 12px; text-align: left; padding: 12px 16px; border: 1px solid var(--fl-line); border-radius: 12px; background: #fffcf0; font: inherit; cursor: pointer; }
	.now button:hover { border-color: #3f6e8c; }
	.to { list-style: none; padding: 0; margin: 12px 0 0; max-width: none; display: grid; gap: 10px; }
	.to li { display: grid; grid-template-columns: minmax(130px, 230px) 1fr 44px; gap: 4px 12px; align-items: center; margin: 0; padding: 0; border: 0; background: none; max-width: none; }
	.to p { grid-column: 1 / -1; margin: 0; font-size: 13px; color: var(--fl-muted); }
	.track { height: 10px; border-radius: 0 4px 4px 0; background: #f3ead0; overflow: hidden; }
	.track span { display: block; height: 100%; background: #3f6e8c; border-radius: 0 4px 4px 0; }
	.n { text-align: right; font-variant-numeric: tabular-nums; font-weight: 500; }
	@media (max-width: 600px) { .to li { grid-template-columns: 1fr 60px 40px; } }
</style>
