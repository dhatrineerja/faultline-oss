<script>
	import { onMount } from 'svelte';
	import AccountBox from './AccountBox.svelte';
	import { recall, remember, opml } from './watch.js';
	import { on as accounts } from './account-config.js';
	import { lastSync } from './sync.js';
	export let data = [];
	export let changes = [];
	export let moves = [];
	export let kept = false; // the My packages page: the kept list, with what changed first
	let text = '';
	let saved = '';
	let blocked = false;
	let ready = false;
	let box; // the sign-in part, on My packages
	let signedIn = false;
	onMount(() => {
		saved = recall(window.localStorage);
		ready = true;
		signedIn = accounts && !!lastSync(window.localStorage);
		if (kept) return void (text = saved = recall(window.localStorage));
		const from = (part) => new URLSearchParams(part.slice(1)).get('packages');
		const listed = from(window.location.hash) ?? from(window.location.search);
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
	$: elsewhere = asked
		.filter(([k]) => !known.has(k))
		.map(([k, name]) => ({ name, k, to: Array.from(moves).filter((m) => key(m.package) === k) }))
		.filter((m) => m.to.length);
	$: missing = asked.filter(([k]) => !known.has(k) && !elsewhere.some((m) => m.k === k)).map(([, name]) => name);
	$: byScore = (a, b) => (a.score ?? 101) - (b.score ?? 101);
	$: groups = [
		{ title: 'Worth a look', rows: found.filter((r) => r.why.length).sort(byScore) },
		{ title: 'Quiet, but probably fine', rows: found.filter((r) => !r.why.length && String(r.possibly_stable) === 'true').sort(byScore) },
		{ title: 'Nothing stands out', rows: found.filter((r) => !r.why.length && String(r.possibly_stable) !== 'true').sort(byScore) }
	].filter((g) => g.rows.length);

	$: mine = new Set(found.map((r) => r.package));
	$: news = Array.from(changes).filter((c) => mine.has(c.package));
	// the kept list holds everything that was asked about, tracked or not; feeds exist only for tracked ones
	$: names = asked.map(([k, name]) => known.get(k)?.package ?? name);
	$: isSaved = saved !== '' && saved === names.join('\n');

	function save(list) {
		blocked = !remember(window.localStorage, list);
		if (blocked) return;
		saved = list.join('\n');
		if (box) box.again();
		else if (signedIn) import('./account.js').then((a) => a.sync()).catch(() => {}); // tried again on My packages
	}

	// the list in this browser changed because the account's did
	function refresh() {
		signedIn = !!lastSync(window.localStorage);
		if (text === saved) text = recall(window.localStorage);
		saved = recall(window.localStorage);
	}

	function feeds() {
		const url = URL.createObjectURL(new Blob([opml(found.map((r) => r.package), window.location.origin)], { type: 'text/x-opml' }));
		Object.assign(document.createElement('a'), { href: url, download: 'faultline-feeds.opml' }).click();
		setTimeout(() => URL.revokeObjectURL(url), 1000);
	}

	async function load(event) {
		const file = event.target.files[0];
		if (file) text = await file.text();
	}
	const example = () => (text = 'requests>=2.31\nflask\nsix\npandas\npydantic\noletools\nhttpx\npygame\n');
</script>

<div class="fl-check">
	{#if kept && accounts}<AccountBox bind:this={box} on:changed={refresh} />{/if}
	{#if kept && ready && !saved}
		<div class="fl-card">
			<h3>Nothing here yet</h3>
			<p>Keep a list of the packages you rely on, and this page shows what changed each time you come back. Two ways to fill it:</p>
			<ul>
				<li><a href="/check/">Check my project</a>, then press "Remember my list"</li>
				<li>Open any package and press "Add to my packages"</li>
			</ul>
			{#if !signedIn}<p class="fl-note">The list is kept in this browser and nowhere else.</p>{/if}
		</div>
	{:else if kept && ready}
		<details>
			<summary>Edit my list</summary>
			<textarea bind:value={text} placeholder={'Paste your requirements.txt here\n\nrequests>=2.31\nflask\npandas'} aria-label="Your requirements"></textarea>
			<div class="actions">
				<label class="file">Choose a file<input type="file" accept=".txt,.toml,.in" on:change={load} /></label>
				<button type="button" on:click={example}>Try an example</button>
				{#if text}<button type="button" on:click={() => (text = '')}>Clear</button>{/if}
			</div>
			<p class="fl-note">{#if signedIn}Only the names of packages Faultline tracks go to your account, when you save.{:else}This runs in your browser. What you paste is not sent anywhere.{/if}</p>
			{#if !isSaved}<div class="actions" style="margin-top:12px"><button type="button" on:click={() => save(names)}>Save changes</button></div>{/if}
		</details>
	{:else if !kept}
		<textarea bind:value={text} placeholder={'Paste your requirements.txt here\n\nrequests>=2.31\nflask\npandas'} aria-label="Your requirements"></textarea>
		<div class="actions">
			<label class="file">Choose a file<input type="file" accept=".txt,.toml,.in" on:change={load} /></label>
			<button type="button" on:click={example}>Try an example</button>
			{#if text}<button type="button" on:click={() => (text = '')}>Clear</button>{/if}
		</div>
		<p class="fl-note">This runs in your browser. What you paste is not sent anywhere.</p>
	{/if}

	{#if text.trim() && !asked.length}
		<p>No package names found in that. A requirements.txt has one package per line.</p>
	{:else if asked.length}
		<p><b>{asked.length} {asked.length === 1 ? 'package' : 'packages'}</b>, {found.length} of them tracked here.</p>
		{#if kept && !news.length}<p><b>Nothing new.</b> No package on your list was archived, marked inactive, got an unfixed advisory or came back after a long silence in the last 90 days. Recording began on 26 December 2026.</p>{/if}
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
						{#if r.moved_to && (r.why.length || String(r.leaving) === 'true')}<p class="via">Others switched to <a href={'/packages/' + r.package + '/#switched'}>{r.moved_to}</a> ({r.moved} publishers{String(r.leaving) === 'true' ? ', most of them in the last year' : ''})</p>{/if}
						{#if r.path}<p class="via">Weakest link: {r.package} → {r.path}</p>{/if}
					</li>
				{/each}
			</ul>
		{/each}
		{#if found.length || elsewhere.length}
			<h3 id="watch">Keep watching these</h3>
			<p>No account needed. Pick whichever suits you:</p>
			<ul class="watch">
				<li>
					{#if signedIn}<b>In your account.</b> Your list is on every device you sign in on. Names Faultline does not track stay in this browser only.{:else}<b>On this device.</b> Your list is kept in this browser and nowhere else. Come back to see what changed.{#if accounts && !kept} <a href="/my/">Sign in on My packages</a> to see it on your other devices.{/if}{/if}
					<div class="actions">
						{#if isSaved}<button type="button" on:click={() => { save([]); if (kept) text = ''; }}>Forget my list</button>{#if !kept}<a href="/my/">Open My packages</a>{/if}
						{:else}<button type="button" on:click={() => save(names)}>Remember my list</button>{/if}
						{#if blocked}<span class="fl-note">Your browser does not allow this page to store anything.</span>{/if}
					</div>
				</li>
				<li>
					<b>In a feed reader.</b> One file adds the feeds of all the tracked packages on your list.
					<div class="actions"><button type="button" on:click={feeds}>Download the feed list</button></div>
				</li>
				<li><b>By email, from GitHub.</b> Add the <a href="https://github.com/dhatrineerja/faultline-oss/blob/main/docs/action.md#get-an-email">Faultline GitHub Action</a> to your repository. It keeps one issue up to date, and GitHub emails you about it.</li>
			</ul>
		{/if}
		{#if elsewhere.length}
			<h3>Not tracked, but others moved on ({elsewhere.length})</h3>
			<ul class="fl-results">
				{#each elsewhere as m}
					<li>
						<div class="top"><a href={'/switches/?from=' + m.k}>{m.name}</a></div>
						<p class="via">Others switched to {m.to.map((t) => `${t.switched_to} (${t.publishers} publishers)`).join(', ')}</p>
					</li>
				{/each}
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
