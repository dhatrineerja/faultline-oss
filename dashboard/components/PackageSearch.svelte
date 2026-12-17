<script>
	import { onMount } from 'svelte';
	export let data = [];
	let query = '';
	onMount(() => {
		query = new URLSearchParams(window.location.search).get('q') || '';
	});

	const words = (s) => (s || '').toLowerCase().split(/[^a-z0-9+#]+/).filter(Boolean);
	const STOP = new Set(['a', 'an', 'the', 'for', 'to', 'of', 'in', 'and', 'with', 'python', 'library', 'package']);

	$: catalogue = Array.from(data).map((r) => ({
		row: r,
		name: words(r.package),
		summary: words(r.summary),
		keywords: words(r.keywords)
	}));

	function match(item, terms) {
		let points = 0;
		const where = new Set();
		for (const t of terms) {
			const hit = (list) => list.some((w) => w === t || (t.length > 2 && w.startsWith(t)));
			let best = 0;
			if (hit(item.name)) { best = 6; where.add('name'); }
			if (hit(item.summary)) { best = Math.max(best, 3); where.add('description'); }
			if (hit(item.keywords)) { best = Math.max(best, 2); where.add('keywords'); }
			if (!best) return null;
			points += best;
		}
		if (item.row.package.toLowerCase() === query.trim().toLowerCase()) points += 100;
		return { points, where: [...where] };
	}

	function reasons(r, where) {
		const out = ['matches its ' + where.join(' and ')];
		if (r.score != null && Number(r.score) >= 60) out.push('health score ' + Number(r.score).toFixed(0));
		if (r.days != null && Number(r.days) <= 180) out.push('released in the last 6 months');
		if (Number(r.used_by) >= 5) out.push('used by ' + r.used_by + ' tracked packages');
		if (String(r.possibly_stable) === 'true') out.push('possibly stable: quiet, but widely relied on');
		return out;
	}

	function cautions(r) {
		const out = [];
		if (String(r.is_archived) === 'true') out.push('archived on GitHub');
		if (String(r.is_inactive) === 'true') out.push('marked inactive on PyPI');
		if (r.status === 'dormant') out.push('no merge or release in 90 days');
		if (r.days != null && Number(r.days) > 730) out.push('no release in 2 years');
		if (Number(r.open_advisories) > 0) out.push('unfixed security advisory');
		return out;
	}

	$: terms = words(query).filter((t) => !STOP.has(t));
	$: results = terms.length
		? catalogue
				.map((item) => ({ item, m: match(item, terms) }))
				.filter((x) => x.m)
				.map(({ item, m }) => {
					const r = item.row;
					const health = r.score == null ? 25 : Number(r.score);
					return {
						...r,
						rank: m.points + health / 25 + Math.log10(1 + Number(r.used_by || 0)) - 2 * cautions(r).length,
						why: reasons(r, m.where),
						but: cautions(r)
					};
				})
				.sort((a, b) => b.rank - a.rank)
		: [];
</script>

<input class="fl-search" type="search" bind:value={query} placeholder="What do you need? e.g. http client, pdf, date parsing" aria-label="Search packages" />

{#if !terms.length}
	<p class="fl-note">Try a task or a name. Results are ordered by how well they match, then by health and how widely they are used.</p>
{:else if !results.length}
	<p class="fl-note">Nothing among the tracked packages matches all of those words. Try fewer.</p>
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
