// Package search: words matched against name, description and keywords, then ordered by how well
// they match, how healthy the package is and how widely it is used. No browser APIs, so it can be
// tested with node.

const words = (s) => (s || '').toLowerCase().split(/[^a-z0-9+#]+/).filter(Boolean);
// A few words that mean the same thing, so "asynchronous http" finds a package that says "async"
const SAME = { asynchronous: 'async', db: 'database', json: 'json', multithreading: 'thread', mail: 'email' };
const STOP = new Set(['a', 'an', 'the', 'for', 'to', 'of', 'in', 'and', 'with', 'python', 'library', 'package',
	// everyday words that say nothing about what a package does
	'failed', 'calls', 'using', 'based', 'simple', 'easy', 'tool', 'tools', 'use', 'make', 'get', 'new', 'best', 'good', 'read']);

const expand = (t) => (SAME[t] && SAME[t] !== t ? [t, SAME[t]] : [t]);

export function prepare(rows) {
	const items = rows.map((row) => ({
		row,
		name: words(row.package),
		summary: words(row.summary),
		keywords: words(row.keywords)
	}));
	// How many packages use each word. Common words ("read", "fast") say little, rare ones ("pdf",
	// "json") say a lot, so rare words count for more.
	const seen = new Map();
	for (const it of items)
		for (const w of new Set([...it.name, ...it.summary, ...it.keywords])) seen.set(w, (seen.get(w) || 0) + 1);
	const weight = (t) => Math.min(1, Math.max(0.15, Math.log(items.length / (1 + (seen.get(t) || 0))) / Math.log(items.length / 20)));
	return { items, weight };
}

// How well one word matches a list of words: the whole word, the start of a word, or inside a name.
function fit(list, t, inside) {
	let best = 0;
	for (const w of list) {
		if (w === t) return 3;
		// the start of a word only counts as a name hit if it is at least half of the word
		if (t.length > 2 && w.startsWith(t)) best = Math.max(best, t.length * 2 >= w.length ? 2 : 1);
		else if (inside && t.length > 3 && w.includes(t)) best = Math.max(best, 1);
	}
	return best;
}

function match(item, terms, query, weight) {
	let points = 0;
	let matched = 0;
	let mainMatched = false;
	const heaviest = Math.max(...terms.map((term) => Math.max(...expand(term).map(weight))));
	const where = new Set();
	for (const term of terms) {
		let best = 0;
		for (const t of expand(term)) {
			const n = fit(item.name, t, true);
			const d = fit(item.summary, t, false);
			const k = fit(item.keywords, t, false);
			// a whole-word hit in the name is worth the most, then the description, then keywords
			const here = Math.max(n ? [0, 3, 5, 6][n] : 0, d ? [0, 1.5, 2.5, 3][d] : 0, k ? [0, 1, 1.5, 2][k] : 0);
			if (here > best) best = here;
			if (n) where.add('name');
			if (d) where.add('description');
			if (k) where.add('keywords');
		}
		const w = Math.max(...expand(term).map(weight));
		if (best) {
			matched++;
			if (w >= 0.5 * heaviest) mainMatched = true;
			points += best * w;
		}
	}
	// at least one of the words that matter most in the query must match
	if (!mainMatched) return null;
	points += 3 * (matched === terms.length);
	if (item.row.package.toLowerCase() === query.trim().toLowerCase()) points += 100;
	return { points, where: [...where], matched, of: terms.length };
}

export function reasons(r, where, matched, of) {
	const out = ['matches its ' + where.join(' and ')];
	if (matched < of) out.push('matches ' + matched + ' of your ' + of + ' words');
	if (r.score != null && Number(r.score) >= 60) out.push('health score ' + Number(r.score).toFixed(0));
	if (r.days != null && Number(r.days) <= 180) out.push('released in the last 6 months');
	if (Number(r.used_by) >= 5) out.push('used by ' + r.used_by + ' tracked packages');
	if (String(r.possibly_stable) === 'true') out.push('possibly stable: quiet, but widely relied on');
	return out;
}

export function cautions(r) {
	const out = [];
	if (String(r.is_archived) === 'true') out.push('archived on GitHub');
	if (String(r.is_inactive) === 'true') out.push('marked inactive on PyPI');
	if (r.status === 'dormant') out.push('no merge or release in 90 days');
	if (r.days != null && Number(r.days) > 730) out.push('no release in 2 years');
	if (Number(r.open_advisories) > 0) out.push('unfixed security advisory');
	return out;
}

export const searchTerms = (query) => words(query).filter((t) => !STOP.has(t));

export function rank(catalogue, query) {
	const terms = searchTerms(query);
	if (!terms.length) return [];
	return catalogue.items
		.map((item) => ({ item, m: match(item, terms, query, catalogue.weight) }))
		.filter((x) => x.m)
		.map(({ item, m }) => {
			const r = item.row;
			const health = r.score == null ? 25 : Number(r.score);
			const but = cautions(r);
			return {
				...r,
				rank: m.points + health / 25 + 1.5 * Math.log10(1 + Number(r.used_by || 0)) - 2 * but.length,
				why: reasons(r, m.where, m.matched, m.of),
				but
			};
		})
		.sort((a, b) => b.rank - a.rank);
}
