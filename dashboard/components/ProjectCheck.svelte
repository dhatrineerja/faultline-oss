<script>
	import { onMount } from 'svelte';
	import { recall, remember, opml } from './watch.js';
	export let data = [];
	export let changes = [];
	let text = '';
	let saved = '';
	let blocked = false;
	onMount(() => {
		saved = recall(window.localStorage);
		const listed = new URLSearchParams(window.location.search).get('packages');
		text = listed ? listed.split(',').join('\n') : saved;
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

	$: mine = new Set(found.map((r) => r.package));
	$: news = Array.from(changes).filter((c) => mine.has(c.package));
	$: names = found.map((r) => r.package);
	$: isSaved = saved !== '' && saved === names.join('\n');

	function save(list) {
		blocked = !remember(window.localStorage, list);
		if (!blocked) saved = list.join('\n');
	}

	function feeds() {
		const url = URL.createObjectURL(new Blob([opml(names, window.location.origin)], { type: 'text/x-opml' }));
		Object.assign(document.createElement('a'), { href: url, download: 'faultline-feeds.opml' }).click();
		setTimeout(() => URL.revokeObjectURL(url), 1000);
	}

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
		{#if news.length}
			<h3>Changed lately ({news.length})</h3>
			<ul class="fl-links">
				{#each news as c}<li><span><a href={'/packages/' + c.package + '/'}>{c.package}</a> {c.text}</span><span>{c.day}</span></li>{/each}
			</ul>
		{/if}
		{#each groups as g}
			<h3>{g.title} ({g.rows.length})</h3>
			<ul class="fl-results">
				{#each g.rows as r}
					<li>
						<div class="top">
							<a href={'/packages/' + r.package + '/'}>{r.package}</a>
							<span>{r.score == null ? 'no score' : 'health ' + Number(r.score).toFixed(0)}{r.recency_score == null ? '' : ' · recency ' + Number(r.recency_score).toFixed(0)}</span>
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
		{#if found.length}
			<h3 id="watch">Keep watching these</h3>
			<p>No account needed. Pick whichever suits you:</p>
			<ul class="watch">
				<li>
					<b>On this device.</b> Your list is kept in this browser and nowhere else. Come back to see what changed.
					<div class="actions">
						{#if isSaved}<button type="button" on:click={() => save([])}>Forget my list</button><span class="fl-note">Saved</span>
						{:else}<button type="button" on:click={() => save(names)}>Remember my list</button>{/if}
						{#if blocked}<span class="fl-note">Your browser does not allow this page to store anything.</span>{/if}
					</div>
				</li>
				<li>
					<b>In a feed reader.</b> One file adds the feeds of all {found.length} packages.
					<div class="actions"><button type="button" on:click={feeds}>Download the feed list</button></div>
				</li>
				<li><b>By email, from GitHub.</b> Add the <a href="https://github.com/dhatrineerja/faultline-oss/blob/main/docs/action.md#get-an-email">Faultline GitHub Action</a> to your repository. It keeps one issue up to date, and GitHub emails you about it.</li>
			</ul>
		{/if}
		{#if missing.length}
			<h3>Not tracked ({missing.length})</h3>
			<p class="fl-note">Faultline covers the 2,000 most downloaded packages, and these are not among them: {missing.join(', ')}.</p>
		{/if}
	{/if}
</div>

<style>
	.watch { list-style: none; padding: 0; display: grid; gap: 12px; }
	.watch li { border: 1px solid var(--fl-line); border-radius: 12px; padding: 14px 18px; background: #fffcf0; margin: 0; }
	.watch .actions { margin: 10px 0 0; align-items: center; }
</style>
