<script>
	import { onMount } from 'svelte';
	export let data = [];
	let text = '';
	onMount(() => {
		const listed = new URLSearchParams(window.location.search).get('packages');
		if (listed) text = listed.split(',').join('\n');
	});

	const key = (name) => name.toLowerCase().replace(/[-_.]+/g, '-');

	// Package names from requirements.txt lines, or from the quoted entries of a pyproject list.
	function namesIn(input) {
		const found = new Map();
		for (let line of input.split(/\r?\n/)) {
			line = line.replace(/(^|\s)#.*$/, '').trim();
			if (!line || line.startsWith('-') || line.startsWith('[') || /^[a-z]+:\/\//i.test(line)) continue;
			const quoted = line.match(/^["']([^"']+)["'],?$/);
			if (quoted) line = quoted[1];
			const m = line.match(/^([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)\s*(\[[^\]]*\])?\s*(?:$|[<>=!~;@(,])/);
			if (!m) continue;
			if (/^(name|version|description|readme|requires-python|dependencies|license)$/i.test(m[1]) && /^\S+\s*=[^=]/.test(line)) continue;
			found.set(key(m[1]), m[1]);
		}
		return [...found];
	}

	function problems(r) {
		const out = [];
		if (String(r.is_archived) === 'true') out.push('archived on GitHub');
		if (String(r.is_inactive) === 'true') out.push('not active on PyPI');
		if (Number(r.open_advisories) > 0) out.push('unfixed security advisory');
		if (r.licence_flags) out.push('GPL or AGPL in its dependency tree: ' + r.licence_flags);
		if (String(r.possibly_stable) !== 'true') {
			if (r.status === 'dormant') out.push('no merge or release in 90 days');
			if (r.score != null && Number(r.score) < 35) out.push('low health score');
			if (r.days != null && Number(r.days) > 730) out.push('no release in 2 years');
		}
		return out;
	}

	$: known = new Map(Array.from(data).map((r) => [key(r.package), r]));
	$: asked = namesIn(text);
	$: found = asked.filter(([k]) => known.has(k)).map(([k]) => ({ ...known.get(k), why: problems(known.get(k)) }));
	$: missing = asked.filter(([k]) => !known.has(k)).map(([, name]) => name);
	$: byScore = (a, b) => (a.score ?? 101) - (b.score ?? 101);
	$: groups = [
		{ title: 'Worth a look', rows: found.filter((r) => r.why.length).sort(byScore) },
		{ title: 'Quiet, but probably fine', rows: found.filter((r) => !r.why.length && String(r.possibly_stable) === 'true').sort(byScore) },
		{ title: 'Nothing stands out', rows: found.filter((r) => !r.why.length && String(r.possibly_stable) !== 'true').sort(byScore) }
	].filter((g) => g.rows.length);

	async function load(event) {
		const file = event.target.files[0];
		if (file) text = await file.text();
	}
	const example = () => (text = 'requests>=2.31\nflask\nsix\npandas\npydantic\noletools\nhttpx\n');
</script>

<div class="fl-check">
	<textarea bind:value={text} placeholder={'Paste your requirements.txt here\n\nrequests>=2.31\nflask\npandas'} aria-label="Your requirements"></textarea>
	<div class="actions">
		<label class="file">Choose a file<input type="file" accept=".txt,.toml,.in" on:change={load} /></label>
		<button type="button" on:click={example}>Try an example</button>
		{#if text}<button type="button" on:click={() => (text = '')}>Clear</button>{/if}
	</div>
	<p class="fl-note">This runs in your browser. What you paste is not sent anywhere.</p>

	{#if text.trim() && !asked.length}
		<p>No package names found in that. A requirements.txt has one package per line.</p>
	{:else if asked.length}
		<p><b>{asked.length} {asked.length === 1 ? 'package' : 'packages'}</b>, {found.length} of them tracked here.</p>
		{#each groups as g}
			<h3>{g.title} ({g.rows.length})</h3>
			<ul class="fl-results">
				{#each g.rows as r}
					<li>
						<div class="top">
							<a href={'/packages/' + r.package + '/'}>{r.package}</a>
							<span>{r.score == null ? 'no score' : Number(r.score).toFixed(1)}</span>
						</div>
						{#if r.why.length}
							<div class="tags" style="margin-top:8px">
								{#each r.why as w}<span class="fl-tag low">{w}</span>{/each}
							</div>
						{/if}
						{#if r.why.length && r.moved_to}<p class="via">Others switched to <a href={'/packages/' + r.package + '/#switched'}>{r.moved_to}</a> ({r.moved} publishers)</p>{/if}
						{#if r.path}<p class="via">Weakest link: {r.package} → {r.path}</p>{/if}
					</li>
				{/each}
			</ul>
		{/each}
		{#if missing.length}
			<h3>Not tracked ({missing.length})</h3>
			<p class="fl-note">Faultline covers the 2,000 most downloaded packages, and these are not among them: {missing.join(', ')}.</p>
		{/if}
	{/if}
</div>
