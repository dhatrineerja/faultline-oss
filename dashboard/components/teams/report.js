// Reading dependency files and building the company report. No browser APIs, so it can be tested
// with `node --test`.

export const key = (name) => name.toLowerCase().replace(/[-_.]+/g, '-');

const NAME = String.raw`[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?`;
const REQUIREMENT = new RegExp(String.raw`^(${NAME})\s*(?:\[[^\]]*\])?\s*(.*)$`);

function requirement(text) {
	const m = text.trim().match(REQUIREMENT);
	if (!m || (m[2] && !/^([<>=!~;@(,])/.test(m[2]))) return null;
	const pin = m[2].match(/^\(?\s*===?\s*([A-Za-z0-9][A-Za-z0-9.!+_-]*)\s*\)?\s*(?:;.*|--hash.*|\\)?$/);
	return { name: m[1], version: pin ? pin[1] : null };
}

function fromRequirements(text) {
	const out = [];
	for (let line of text.split(/\r?\n/)) {
		line = line.replace(/(^|\s)#.*$/, '').trim();
		if (!line || line.startsWith('-') || /^[a-z+]+:\/\//i.test(line)) continue;
		const r = requirement(line);
		if (r) out.push(r);
	}
	return out;
}

function fromLock(text) {
	const out = [];
	for (const block of text.split(/^\[\[package\]\]\s*$/m).slice(1)) {
		const head = block.split(/^\[/m)[0];
		const name = head.match(/^name\s*=\s*"([^"]+)"/m);
		const version = head.match(/^version\s*=\s*"([^"]+)"/m);
		// uv lists the project itself and local workspace members; they are not dependencies
		if (!name || /^source\s*=\s*\{\s*(editable|virtual|directory)/m.test(head)) continue;
		out.push({ name: name[1], version: version ? version[1] : null });
	}
	return out;
}

function fromPyproject(text) {
	const out = [];
	let section = '';
	let inList = false;
	for (const raw of text.split(/\r?\n/)) {
		const line = raw.trim();
		if (!inList && /^\[.*\]$/.test(line)) {
			section = line;
			continue;
		}
		let rest = null;
		// [project] dependencies, and every list in the optional groups (extras, PEP 735)
		const start =
			section === '[project]'
				? /^dependencies\s*=\s*\[/
				: section === '[project.optional-dependencies]' || section === '[dependency-groups]'
					? /^[A-Za-z0-9_.-]+\s*=\s*\[/
					: null;
		if (inList) rest = line;
		else if (start && start.test(line)) {
			inList = true;
			rest = line.replace(/^[A-Za-z0-9_.-]+\s*=\s*\[/, '');
		}
		if (rest !== null) {
			const strings = /"((?:[^"\\]|\\.)*)"|'([^']*)'/g;
			for (const m of rest.matchAll(strings)) {
				const r = requirement(m[1] ?? m[2]);
				if (r) out.push(r);
			}
			if (rest.replace(strings, '').replace(/#.*$/, '').includes(']')) inList = false;
			continue;
		}
		if (/^\[tool\.poetry(\.group\.[^.]+)?\.dependencies\]$/.test(section)) {
			const m = line.match(new RegExp(`^"?(${NAME})"?\\s*=`));
			if (m && key(m[1]) !== 'python') out.push({ name: m[1], version: null });
		}
	}
	return out;
}

export function parseFile(filename, text) {
	const base = filename.split(/[\\/]/).pop().toLowerCase();
	if (base === 'uv.lock' || base === 'poetry.lock') return fromLock(text);
	if (base.endsWith('.toml')) return fromPyproject(text);
	return fromRequirements(text);
}

/** Merge the packages of several files of one repo. A pinned version beats an unpinned one. */
export function mergePackages(lists) {
	const seen = new Map();
	for (const p of lists.flat()) {
		const k = key(p.name);
		if (!seen.has(k) || (!seen.get(k).version && p.version)) seen.set(k, p);
	}
	return [...seen.values()];
}

const yes = (v) => String(v) === 'true';

export function problemsOf(r) {
	const out = [];
	const add = (weight, text) => out.push({ weight, text });
	if (yes(r.is_archived)) add(5, 'archived on GitHub');
	if (yes(r.is_inactive)) add(5, 'not active on PyPI');
	if (Number(r.open_advisories) > 0) add(5, 'unfixed security advisory on its newest release');
	if (r.licence_flags) add(3, 'GPL or AGPL in its dependency tree');
	if (!yes(r.possibly_stable)) {
		if (r.score != null && Number(r.score) < 35) add(3, 'low maintenance activity');
		if (r.days != null && Number(r.days) > 730) add(3, 'no release in 2 years');
		if (r.status === 'dormant') add(2, 'no merge or release in 90 days');
	}
	return out;
}

/** projects: [{name, packages: [{name, version}]}]; rows: one per tracked package. */
export function buildReport(projects, rows) {
	const known = new Map(rows.map((r) => [key(r.package), r]));
	const used = new Map();
	for (const project of projects) {
		for (const p of project.packages) {
			const k = key(p.name);
			if (!used.has(k)) used.set(k, { key: k, name: p.name, repos: [], versions: new Set() });
			const u = used.get(k);
			if (!u.repos.includes(project.name)) u.repos.push(project.name);
			if (p.version) u.versions.add(p.version);
		}
	}
	const tracked = [];
	const untracked = [];
	for (const u of used.values()) {
		const r = known.get(u.key);
		if (!r) {
			untracked.push(u);
			continue;
		}
		const problems = problemsOf(r);
		const severity = problems.reduce((s, p) => s + p.weight, 0);
		tracked.push({
			...r,
			key: u.key,
			repos: u.repos,
			versions: [...u.versions],
			problems,
			priority: severity * u.repos.length,
			stable: !problems.length && yes(r.possibly_stable)
		});
	}
	tracked.sort((a, b) => b.priority - a.priority || b.repos.length - a.repos.length || a.package.localeCompare(b.package));
	const scores = tracked.filter((t) => t.score != null).map((t) => Number(t.score)).sort((a, b) => a - b);
	const mid = scores.length >> 1;
	const perRepo = projects.map((project) => {
		const keys = new Set(project.packages.map((p) => key(p.name)));
		const mine = tracked.filter((t) => keys.has(t.key));
		return {
			name: project.name,
			total: keys.size,
			tracked: mine.length,
			worth: mine.filter((t) => t.problems.length).length,
			worst: mine.find((t) => t.problems.length)?.package ?? null
		};
	});
	return {
		total: used.size,
		tracked,
		untracked: untracked.map((u) => u.name).sort(),
		worth: tracked.filter((t) => t.problems.length),
		stable: tracked.filter((t) => t.stable),
		median: scores.length ? (scores.length % 2 ? scores[mid] : (scores[mid - 1] + scores[mid]) / 2) : null,
		perRepo
	};
}

export function toCsv(report) {
	const cell = (v) => {
		let s = v == null ? '' : String(v);
		if (/^[=+\-@\t]/.test(s)) s = "'" + s; // keep spreadsheets from reading it as a formula
		return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
	};
	const lines = [['package', 'health_score', 'used_in_repos', 'repos', 'versions', 'findings', 'weakest_link', 'others_switched_to']];
	for (const t of report.tracked)
		lines.push([t.package, t.score, t.repos.length, t.repos.join('; '), t.versions.join('; '), t.problems.map((p) => p.text).join('; '), t.path, t.problems.length ? t.moved_to : '']);
	for (const name of report.untracked) lines.push([name, '', '', '', '', 'not tracked by Faultline', '', '']);
	return lines.map((l) => l.map(cell).join(',')).join('\n');
}
