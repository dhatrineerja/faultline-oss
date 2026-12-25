<script>
	import { onMount } from 'svelte';
	import { parseFile, mergePackages, buildReport, toCsv, toRecord, key } from './teams/report.js';
	import { parseSbom, looksLikeSbom } from './teams/sbom.js';
	export let data = [];
	export let meta = []; // one row: the date and formula version of the health data

	const FILES = ['requirements.txt', 'pyproject.toml', 'uv.lock', 'poetry.lock'];
	const MAX_REPOS = 30;
	const isDependencyFile = (name) => FILES.includes(name) || /^requirements.*\.txt$/.test(name) || looksLikeSbom(name);

	let company = '';
	let projects = [];
	let source = '';
	let busy = '';
	let message = '';
	let selected = null;
	let advisories = null;
	let checking = false;
	let includeOthers = false;

	// A fingerprint of each file, so the record shows exactly what was reviewed
	async function fingerprint(name, bytes) {
		const hash = await crypto.subtle.digest('SHA-256', bytes);
		return { name, sha256: [...new Uint8Array(hash)].map((b) => b.toString(16).padStart(2, '0')).join('') };
	}

	function add(name, packages, files = [], others = 0) {
		if (!packages.length) return false;
		let unique = name;
		for (let n = 2; projects.some((p) => p.name === unique); n++) unique = `${name} (${n})`;
		projects = [...projects, { name: unique, packages, files, others }];
		advisories = null;
		return true;
	}

	async function addFiles(event) {
		message = '';
		const groups = new Map();
		const unread = [];
		for (const file of event.target.files) {
			const path = file.webkitRelativePath;
			if (path && (!isDependencyFile(file.name) || /(^|\/)(node_modules|\.venv|venv|\.git|site-packages)\//.test(path))) continue;
			const parts = path ? path.split('/') : [];
			const name = !path ? file.name.replace(/(\.(cdx|spdx))?\.(txt|toml|lock|in|json)$/, '') : parts.length > 2 ? parts[1] : parts[0];
			const bytes = await file.arrayBuffer();
			const text = new TextDecoder().decode(bytes);
			let read;
			try {
				read = file.name.toLowerCase().endsWith('.json') ? parseSbom(text) : { packages: parseFile(file.name, text), others: 0 };
			} catch (e) {
				unread.push(`${file.name} ${e.message}.`);
				continue;
			}
			if (!groups.has(name)) groups.set(name, { lists: [], files: [], others: 0 });
			const group = groups.get(name);
			group.lists.push(read.packages);
			group.others += read.others;
			group.files.push(await fingerprint(path || file.name, bytes));
		}
		let added = 0;
		for (const [name, g] of groups) added += add(name, mergePackages(g.lists), g.files, g.others);
		if (!added && !unread.length) message = 'No Python packages found in those files. We read requirements.txt, pyproject.toml, uv.lock, poetry.lock, and CycloneDX or SPDX files in JSON.';
		else message = unread.join(' ');
		event.target.value = '';
	}

	async function addFromGitHub() {
		message = '';
		const lines = source.split(/[\s,]+/).map((s) => s.replace(/^https?:\/\/github\.com\//i, '').replace(/(\.git)?\/*$/, '')).filter(Boolean);
		if (!lines.length) return;
		busy = 'Looking on GitHub…';
		let repos = [];
		let skipped = 0;
		try {
			for (const line of lines) {
				if (/^[\w.-]+\/[\w.-]+/.test(line)) repos.push(line.split('/').slice(0, 2).join('/'));
				else if (/^[\w.-]+$/.test(line)) {
					const res = await fetch(`https://api.github.com/users/${line}/repos?per_page=100&sort=pushed`);
					if (res.status === 404) throw new Error(`GitHub has no user or organisation called ${line}.`);
					if (!res.ok) throw new Error('GitHub is limiting requests from your connection right now. Try again later, or paste the repo links instead.');
					const list = (await res.json()).filter((r) => !r.fork && !r.archived);
					repos.push(...list.map((r) => r.full_name));
					if (!company) company = line;
				}
			}
			repos = [...new Set(repos)];
			skipped = Math.max(0, repos.length - MAX_REPOS);
			repos = repos.slice(0, MAX_REPOS);
			let done = 0, added = 0;
			for (let at = 0; at < repos.length; at += 6) {
				await Promise.all(repos.slice(at, at + 6).map(async (repo) => {
					const lists = [], files = [];
					for (const file of FILES) {
						const res = await fetch(`https://raw.githubusercontent.com/${repo}/HEAD/${file}`).catch(() => null);
						if (!res?.ok) continue;
						const bytes = await res.arrayBuffer();
						lists.push(parseFile(file, new TextDecoder().decode(bytes)));
						files.push(await fingerprint(`github.com/${repo}/${file}`, bytes));
					}
					added += add(repo.split('/')[1], mergePackages(lists), files);
					busy = `Read ${++done} of ${repos.length} repos…`;
				}));
			}
			if (!added) message = 'No Python dependency files found in those repos. Private repos cannot be read from a link: drop their files in instead.';
			else source = '';
			if (skipped) message += ` Only the first ${MAX_REPOS} repos were read.`;
		} catch (e) {
			message = e.message;
		}
		busy = '';
	}

	function example() {
		const p = (s) => s.split(' ').map((x) => ({ name: x.split('==')[0], version: x.split('==')[1] ?? null }));
		company = 'Acme';
		advisories = null;
		message = '';
		projects = [
			{ name: 'billing-api', packages: p('flask requests six jinja2==2.10 pdfkit python-jose acme-auth') },
			{ name: 'payments', packages: p('flask requests httpx pydantic python-jose orjson') },
			{ name: 'data-jobs', packages: p('pandas numpy requests six scrapy acme-warehouse') },
			{ name: 'security-tools', packages: p('oletools requests click rich') },
			{ name: 'admin', packages: p('django requests six pillow oletools acme-auth') }
		];
	}

	const remove = (name) => {
		projects = projects.filter((p) => p.name !== name);
		advisories = null;
	};

	onMount(() => {
		if (new URLSearchParams(window.location.search).has('example')) example();
	});

	$: rows = Array.from(data);
	$: report = projects.length && rows.length ? buildReport(projects, rows) : null;
	$: byKey = new Map(rows.map((r) => [key(r.package), r]));

	$: weak = (() => {
		if (!report) return [];
		const map = new Map();
		for (const t of report.tracked) {
			if (!t.path) continue;
			const end = t.path.split(' → ').pop();
			if (!map.has(end)) map.set(end, { name: end, via: [], repos: new Set(), indirect: !report.tracked.some((x) => x.key === key(end)) });
			map.get(end).via.push(t.package);
			t.repos.forEach((r) => map.get(end).repos.add(r));
		}
		return [...map.values()].map((w) => ({ ...w, repos: [...w.repos], score: byKey.get(key(w.name))?.score }))
			.sort((a, b) => b.repos.length - a.repos.length || b.via.length - a.via.length).slice(0, 12);
	})();

	// graph: repos | their packages | the weakest link behind each package
	const ROW = 30, W = 1000, COL = [10, 370, 750], BOX = 240;
	$: graph = (() => {
		if (!report) return null;
		const pkgs = report.tracked.slice(0, 22);
		const ends = [...new Set(pkgs.filter((t) => t.path).map((t) => t.path.split(' → ').pop()))];
		const cols = [projects.map((p) => p.name), pkgs.map((t) => t.package), ends];
		const height = Math.max(...cols.map((c) => c.length)) * ROW + 40;
		const nodes = [], at = new Map();
		cols.forEach((names, c) => {
			const top = 34 + (height - 40 - names.length * ROW) / 2;
			names.forEach((name, i) => {
				const t = c === 1 ? pkgs[i] : null;
				const node = { id: c + ':' + name, name, x: COL[c], y: top + i * ROW, kind: c === 0 ? 'repo' : c === 2 ? 'weak' : t.problems.length ? 'bad' : t.stable ? 'stable' : 'ok' };
				nodes.push(node);
				at.set(node.id, node);
			});
		});
		const edges = [];
		for (const t of pkgs) {
			for (const r of t.repos) edges.push({ a: at.get('0:' + r), b: at.get('1:' + t.package) });
			if (t.path) edges.push({ a: at.get('1:' + t.package), b: at.get('2:' + t.path.split(' → ').pop()), weak: true });
		}
		return { nodes, edges, height, more: report.tracked.length - pkgs.length };
	})();

	$: lit = (() => {
		if (!graph || !selected) return null;
		const ids = new Set([selected]);
		const col = selected[0];
		for (const e of graph.edges) {
			if (col === '0' && e.a.id === selected) ids.add(e.b.id);
			if (col === '2' && e.b.id === selected) ids.add(e.a.id);
			if (col === '1' && (e.a.id === selected || e.b.id === selected)) { ids.add(e.a.id); ids.add(e.b.id); }
		}
		for (const e of graph.edges) {
			if (col === '0' && e.weak && ids.has(e.a.id)) ids.add(e.b.id);
			if (col === '2' && !e.weak && ids.has(e.b.id)) ids.add(e.a.id);
		}
		return ids;
	})();

	const curve = (e) => {
		const x1 = e.a.x + BOX, y1 = e.a.y + 11, x2 = e.b.x, y2 = e.b.y + 11, m = (x1 + x2) / 2;
		return `M${x1},${y1} C${m},${y1} ${m},${y2} ${x2},${y2}`;
	};
	const short = (s) => (s.length > 28 ? s.slice(0, 27) + '…' : s);
	const pick = (id) => (selected = selected === id ? null : id);

	async function checkVersions() {
		checking = true;
		const asked = [];
		for (const t of report.tracked) for (const v of t.versions) asked.push({ name: t.package, version: v });
		if (includeOthers) for (const o of report.others) for (const v of o.versions) asked.push({ name: o.name, version: v });
		try {
			const found = [];
			for (let at = 0; at < asked.length; at += 500) {
				const part = asked.slice(at, at + 500);
				const res = await fetch('https://api.osv.dev/v1/querybatch', {
					method: 'POST',
					headers: { 'content-type': 'application/json' },
					body: JSON.stringify({ queries: part.map((q) => ({ package: { ecosystem: 'PyPI', name: q.name }, version: q.version })) })
				});
				if (!res.ok) throw new Error();
				(await res.json()).results.forEach((r, i) => {
					const ids = (r.vulns ?? []).map((v) => v.id);
					const ghsa = ids.filter((id) => id.startsWith('GHSA'));
					if (ids.length) found.push({ ...part[i], ids: ghsa.length ? ghsa : ids });
				});
			}
			advisories = { asked, found, at: new Date().toISOString() };
		} catch {
			advisories = { error: 'OSV could not be reached. Try again in a minute.' };
		}
		checking = false;
	}

	$: about = Array.from(meta)[0] ?? null;
	$: othersPinned = report ? report.others.reduce((n, o) => n + o.versions.length, 0) : 0;
	$: notPypi = projects.reduce((n, p) => n + (p.others ?? 0), 0);
	$: noVersion = report ? [...report.tracked, ...report.others].filter((p) => !p.versions.length).length : 0;
	$: today = report && new Date().toISOString().slice(0, 10);

	function download(kind) {
		const madeAt = new Date().toISOString();
		const text = kind === 'csv' ? toCsv(report, { advisories, meta: about, madeAt }) : JSON.stringify(toRecord({ company, projects, report, advisories, meta: about, madeAt }), null, 2);
		const url = URL.createObjectURL(new Blob([text], { type: kind === 'csv' ? 'text/csv' : 'application/json' }));
		const a = Object.assign(document.createElement('a'), { href: url, download: `${company || 'company'}-dependency-review-${madeAt.slice(0, 10)}.${kind}` });
		a.click();
		setTimeout(() => URL.revokeObjectURL(url), 1000);
	}
	const link = (name) => '/packages/' + name + '/';
</script>

<div class="fl-team">
	<div class="input">
		<label>Company or team name (optional)<input type="text" bind:value={company} placeholder="Acme" /></label>
		<div class="ways">
			<div class="fl-card">
				<h3>Public repos</h3>
				<p class="fl-note">An organisation name, or repo links, one per line.</p>
				<textarea bind:value={source} placeholder={'pallets\nor\nhttps://github.com/psf/requests'} aria-label="GitHub organisation or repo links"></textarea>
				<button type="button" on:click={addFromGitHub} disabled={!!busy}>{busy || 'Read from GitHub'}</button>
			</div>
			<div class="fl-card">
				<h3>Private repos or an SBOM</h3>
				<p class="fl-note">Add their <code>requirements.txt</code>, <code>pyproject.toml</code>, <code>uv.lock</code> or <code>poetry.lock</code>, or an SBOM (CycloneDX or SPDX, as JSON). A folder with one subfolder per repo works best.</p>
				<div class="buttons">
					<label class="file">Choose a folder<input type="file" webkitdirectory on:change={addFiles} /></label>
					<label class="file">Choose files<input type="file" multiple accept=".txt,.toml,.lock,.in,.json" on:change={addFiles} /></label>
				</div>
				<p class="fl-note">Files are read in your browser and are not uploaded.</p>
			</div>
		</div>
		{#if message}<p class="message">{message}</p>{/if}
		{#if projects.length}
			<ul class="chips">
				{#each projects as p}
					<li>{p.name} <span>{new Set(p.packages.map((x) => key(x.name))).size}</span><button type="button" on:click={() => remove(p.name)} aria-label={'Remove ' + p.name}>×</button></li>
				{/each}
			</ul>
		{:else}
			<p><button type="button" on:click={example}>See it with an example company</button></p>
		{/if}
	</div>

	{#if report}
		<div class="report">
			<div class="title">
				<h2>{company || 'Your'}{company ? ' dependency report' : ' dependency report'}</h2>
				<div class="buttons">
					<button type="button" on:click={() => window.print()}>Save as PDF</button>
					<button type="button" on:click={() => download('csv')}>Download CSV</button>
				</div>
			</div>
			<div class="tiles">
				<div class="fl-stat"><div class="n">{projects.length}</div><div class="l">{projects.length === 1 ? 'Repo' : 'Repos'}</div></div>
				<div class="fl-stat"><div class="n">{report.total}</div><div class="l">Packages</div></div>
				<div class="fl-stat"><div class="n">{report.worth.length}</div><div class="l">Worth a look</div></div>
				<div class="fl-stat"><div class="n">{report.median == null ? '–' : Math.round(report.median)}</div><div class="l">Median health score</div></div>
			</div>
			<div class="fl-call"><p><b>We could check {report.tracked.length} of your {report.total} packages.</b> Faultline tracks the 2,000 most downloaded Python packages. Everything below is about those {report.tracked.length}; the rest are listed at the end. The health score measures recent maintenance activity, so read a low score as a reason to look, not as proof something is wrong.</p></div>

			<h3>Fix first</h3>
			{#if report.worth.length}
				<p class="fl-note">Ordered by how serious the findings are and how many of your repos use the package.</p>
				<ol class="findings">
					{#each report.worth.slice(0, 15) as t}
						<li>
							<div class="top"><a href={link(t.package)}>{t.package}</a><span>in {t.repos.length} of {projects.length} repos · {t.score == null ? 'no score' : 'health ' + Number(t.score).toFixed(0)}{t.recency_score == null ? '' : ' · recency ' + Number(t.recency_score).toFixed(0)}</span></div>
							<div class="tags">{#each t.problems as p}<span class="fl-tag low">{p.text}</span>{/each}</div>
							<p class="fl-note">{t.repos.join(', ')}</p>
							{#if t.moved_to}<p class="alt">Others switched to: <a href={link(t.package) + '#switched'}>{t.moved_to}</a> ({t.moved} publishers)</p>{/if}
							{#if t.alt}<p class="alt">Similar, and scores higher: <a href={link(t.alt)}>{t.alt}</a> ({Number(t.alt_score).toFixed(0)})</p>{/if}
						</li>
					{/each}
				</ol>
			{:else}
				<p>Nothing stood out in the packages we could check.</p>
			{/if}

			{#if graph && report.tracked.length}
				<h3>Dependency map</h3>
				<p class="fl-note">Your repos on the left, what they use in the middle, and the weakest link behind each package on the right. Click anything to see what it touches.{graph.more > 0 ? ` Showing the 22 most important packages; ${graph.more} more are in the CSV.` : ''}</p>
				<div class="legend"><span class="bad">worth a look</span><span class="stable">quiet, probably fine</span><span class="ok">nothing stands out</span><span class="weak">weakest link</span></div>
				<div class="graph">
					<svg viewBox="0 0 {W} {graph.height}" role="img" aria-label="Map of repositories, the packages they use and the weakest link behind each package">
						<text class="head" x={COL[0]} y="16">Your repos</text>
						<text class="head" x={COL[1]} y="16">They use</text>
						<text class="head" x={COL[2]} y="16">Weakest link behind it</text>
						{#each graph.edges as e}
							<path d={curve(e)} class="edge" class:weak={e.weak} class:on={lit && lit.has(e.a.id) && lit.has(e.b.id)} class:off={lit && !(lit.has(e.a.id) && lit.has(e.b.id))} />
						{/each}
						{#each graph.nodes as n (n.id)}
							<g class="node {n.kind}" class:off={lit && !lit.has(n.id)} role="button" tabindex="0" on:click={() => pick(n.id)} on:keydown={(ev) => ev.key === 'Enter' && pick(n.id)}>
								<title>{n.name}</title>
								<rect x={n.x} y={n.y} width={BOX} height="23" rx="11.5" />
								<text x={n.x + 14} y={n.y + 15.5}>{short(n.name)}</text>
							</g>
						{/each}
					</svg>
				</div>
			{/if}

			<h3>By repo</h3>
			<div class="scroll"><table>
				<thead><tr><th>Repo</th><th>Packages</th><th>Checked</th><th>Worth a look</th><th>Start with</th></tr></thead>
				<tbody>
					{#each report.perRepo as r}
						<tr><td>{r.name}</td><td>{r.total}</td><td>{r.tracked}</td><td>{r.worth}</td><td>{#if r.worst}<a href={link(r.worst)}>{r.worst}</a>{:else}–{/if}</td></tr>
					{/each}
				</tbody>
			</table></div>

			{#if weak.length}
				<h3>Weak links</h3>
				<p class="fl-note">The dependency that adds the most risk to each package you use. Some of these you never chose.</p>
				<div class="scroll"><table>
					<thead><tr><th>Weak link</th><th>Comes in through</th><th>Repos affected</th></tr></thead>
					<tbody>
						{#each weak as w}
							<tr><td>{w.name}{#if w.indirect}<span class="fl-tag stable">you don't list it</span>{/if}</td><td>{w.via.join(', ')}</td><td>{w.repos.length}</td></tr>
						{/each}
					</tbody>
				</table></div>
			{/if}

			<h3>Security, for the versions you use</h3>
			{#if advisories?.error}
				<p>{advisories.error}</p>
			{:else if advisories}
				{#if advisories.found.length}
					<div class="scroll"><table>
						<thead><tr><th>Package</th><th>Your version</th><th>Known advisories</th></tr></thead>
						<tbody>
							{#each advisories.found as a}
								<tr><td>{a.name}</td><td>{a.version}</td><td>{#each a.ids.slice(0, 5) as id, i}{i ? ', ' : ''}<a href={'https://osv.dev/vulnerability/' + id} target="_blank" rel="noopener">{id}</a>{/each}{a.ids.length > 5 ? ` and ${a.ids.length - 5} more` : ''}</td></tr>
							{/each}
						</tbody>
					</table></div>
				{:else}
					<p>OSV lists nothing for the {advisories.asked.length} pinned versions we checked.</p>
				{/if}
			{/if}
			{#if !advisories || advisories.error}
				{#if othersPinned}
					<label class="tick noprint"><input type="checkbox" bind:checked={includeOthers} /> Also look up the {othersPinned} pinned versions Faultline does not track. This sends their names too, including any internal packages.</label>
				{/if}
				{#if report.tracked.some((t) => t.versions.length) || (includeOthers && othersPinned)}
					<p class="fl-note noprint">This looks up your pinned versions on OSV.dev. It is the one step that sends anything out: the names and versions of tracked packages go to OSV{includeOthers ? ', and the rest too, because you ticked the box' : ''}. Nothing runs until you press it.</p>
					<p><button type="button" on:click={checkVersions} disabled={checking}>{checking ? 'Checking…' : 'Check my versions'}</button></p>
				{:else}
					<p class="fl-note noprint">None of these files pin exact versions, so there is nothing to check. A uv.lock or poetry.lock has them.</p>
				{/if}
			{/if}

			<h3>Licences</h3>
			{#if report.tracked.some((t) => t.licence_flags)}
				<ul>{#each report.tracked.filter((t) => t.licence_flags) as t}<li><a href={link(t.package)}>{t.package}</a> is permissively licensed and pulls in GPL or AGPL code: {t.licence_flags}. Used in {t.repos.join(', ')}.</li>{/each}</ul>
				<p class="fl-note">Read automatically from PyPI metadata. Not legal advice.</p>
			{:else}
				<p>No GPL or AGPL dependencies found behind the permissive packages we could check.</p>
			{/if}

			{#if report.stable.length}
				<h3>Looks quiet, probably fine</h3>
				<p>{#each report.stable as t, i}{i ? ', ' : ''}<a href={link(t.package)}>{t.package}</a>{/each}</p>
				<p class="fl-note">Little recent activity, but widely relied on, not archived and no unfixed advisory that we know of. These are probably finished, so we left them out of Fix first.</p>
			{/if}

			{#if report.tracked.some((t) => t.growth || t.returned_on)}
				<h3>Changing around you</h3>
				<ul>
					{#each report.tracked.filter((t) => t.returned_on) as t}<li><a href={link(t.package)}>{t.package}</a> released again on {t.returned_on} after two or more years of silence. Read the changes before upgrading.</li>{/each}
					{#each report.tracked.filter((t) => t.growth) as t}<li><a href={link(t.package)}>{t.package}</a> downloads grew {Number(t.growth).toFixed(1)}× in 90 days.</li>{/each}
				</ul>
			{/if}

			{#if report.untracked.length}
				<h3>Not tracked ({report.untracked.length})</h3>
				<p class="fl-note">These are outside the 2,000 packages Faultline tracks, or are your own, so there is no health data for them: {report.untracked.join(', ')}.</p>
			{/if}

			<h3 id="record">Review record</h3>
			<p>Made on {today} (UTC){#if about}, with health data from {about.as_of}{/if}. If you sell software or connected products in the EU, the <a href="https://eur-lex.europa.eu/eli/reg/2024/2847/oj" target="_blank" rel="noopener">Cyber Resilience Act</a> will ask you to exercise due diligence on the components you build in, open source included, from 11 December 2027. Its recital 34 names four kinds of check. This is what the report has for each:</p>
			<div class="scroll"><table>
				<thead><tr><th>Check named in recital 34</th><th>In this report</th></tr></thead>
				<tbody>
					<tr><td>The component gets regular security updates, for example from its update history</td><td>In part: the time since the last release, and whether it is archived or marked inactive, for {report.tracked.length} of {report.total} packages. It does not separate security updates from other releases.</td></tr>
					<tr><td>It is free from vulnerabilities listed in public databases</td><td>{#if advisories?.asked}In part: {advisories.asked.length} exact versions looked up on OSV on {advisories.at.slice(0, 10)}, {advisories.found.length} with known advisories.{:else}Not done yet. Use "Check my versions" above.{/if}{noVersion ? ` ${noVersion} packages have no exact version in your files, so they cannot be looked up.` : ''}</td></tr>
					<tr><td>Its manufacturer has shown conformity, for example with a CE marking</td><td>Not covered.</td></tr>
					<tr><td>Further security tests</td><td>Not covered.</td></tr>
				</tbody>
			</table></div>
			{#if notPypi}<p>{notPypi} entries in your SBOM are not PyPI packages. They were counted and not checked.</p>{/if}
			<p class="fl-note">This supports your review. It does not decide whether a component is acceptable, and having it does not make a product compliant. Not legal advice.</p>
			<p class="noprint"><button type="button" on:click={() => download('json')}>Download the record</button></p>
			<p class="fl-note noprint">One JSON file with the date, a fingerprint of every file you gave us, and each package with what was and was not checked. The CSV has the same packages with empty columns for your decision and reviewer.</p>
		</div>
	{/if}
</div>

<style>
	.input label { display: grid; gap: 6px; font-size: 14px; margin-top: 18px; }
	input[type='text'], textarea { width: 100%; padding: 11px 14px; border: 1.5px solid var(--fl-line); border-radius: 12px; background: #fffdf5; color: var(--fl-walnut); font-size: 15px; }
	.input > label { max-width: 340px; }
	textarea { min-height: 96px; margin: 10px 0; resize: vertical; }
	.ways { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; }
	.ways h3 { margin: 0 0 4px; }
	button, .file { display: inline-block !important; padding: 9px 18px; border-radius: 999px; border: 1.5px solid var(--fl-walnut); background: transparent; color: var(--fl-walnut); font-size: 15px; cursor: pointer; margin: 0; }
	button:disabled { opacity: 0.55; cursor: default; }
	.file input { display: none; }
	.tick { display: flex; gap: 8px; align-items: flex-start; font-size: 14px; margin: 10px 0; }
	.tick input { margin-top: 4px; }
	.buttons { display: flex; flex-wrap: wrap; gap: 10px; margin: 12px 0; }
	.message { color: #A8452E; }
	.chips { display: flex; flex-wrap: wrap; gap: 8px; list-style: none; padding: 0; margin: 16px 0; }
	.chips li { display: flex; align-items: center; gap: 8px; padding: 6px 8px 6px 14px; border-radius: 999px; background: var(--fl-line); font-size: 14px; }
	.chips button { border: 0; padding: 0 6px; font-size: 18px; line-height: 1; }
	.report { margin-top: 34px; }
	.report h3 { margin: 38px 0 10px; }
	.title { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; }
	.tiles { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 14px 0 18px; }
	.findings { list-style: none; padding: 0; display: grid; gap: 12px; margin: 12px 0 0; }
	.findings li { border: 1px solid var(--fl-line); border-radius: 12px; padding: 14px 18px; background: #fffcf0; break-inside: avoid; }
	.findings .top { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px; margin-bottom: 8px; }
	.findings .top a { font-weight: 600; color: var(--fl-blue); }
	.findings .top span { font-size: 14px; }
	.findings p { margin: 8px 0 0; }
	.alt { font-size: 14px; }
	.tags { display: flex; flex-wrap: wrap; gap: 6px; }
	.scroll { overflow-x: auto; margin: 10px 0 14px; }
	table { width: 100%; border-collapse: collapse; font-size: 14px; }
	th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--fl-line); vertical-align: top; }
	th { background: #BCD1DE; font-weight: 500; }
	td .fl-tag { margin-left: 8px; }
	.graph { overflow-x: auto; border: 1px solid var(--fl-line); border-radius: 14px; background: #fffcf0; padding: 10px; margin-top: 10px; }
	svg { display: block; width: 100%; min-width: 760px; height: auto; }
	.head { font-size: 12px; fill: #7a6352; }
	.edge { fill: none; stroke: #cbbfa3; stroke-width: 1.2; transition: opacity 0.2s; }
	.edge.weak { stroke: #A8452E; stroke-dasharray: 3 3; }
	.edge.on { stroke-width: 2.2; }
	.edge.off { opacity: 0.1; }
	.node { cursor: pointer; transition: opacity 0.2s; }
	.node:focus { outline: none; }
	.node:focus-visible rect { stroke-width: 2.5; }
	.node.off { opacity: 0.18; }
	.node rect { stroke: #5E422E; stroke-width: 1; }
	.node text { font-size: 12px; fill: #3A2A1B; }
	.node.repo rect { fill: #5E422E; }
	.node.repo text { fill: #FFF9E3; }
	.node.bad rect { fill: #F0CFC5; stroke: #A8452E; }
	.node.stable rect { fill: #FFEFB9; }
	.node.ok rect { fill: #BCD1DE; }
	.node.weak rect { fill: #fffdf5; stroke: #A8452E; stroke-dasharray: 3 3; }
	.legend { display: flex; flex-wrap: wrap; gap: 8px; font-size: 12px; margin-top: 10px; }
	.legend span { padding: 4px 10px; border-radius: 999px; border: 1px solid #5E422E; }
	.legend .bad { background: #F0CFC5; border-color: #A8452E; }
	.legend .stable { background: #FFEFB9; }
	.legend .ok { background: #BCD1DE; }
	.legend .weak { border: 1px dashed #A8452E; }
	@media (max-width: 700px) {
		.ways { grid-template-columns: 1fr; }
		.tiles { grid-template-columns: 1fr 1fr; }
	}
	@media print {
		.input, .buttons, button, .noprint { display: none !important; }
		.report { margin-top: 0; }
		* { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
		.tiles, table, .graph { break-inside: avoid; }
		svg { min-width: 0; }
	}
</style>
