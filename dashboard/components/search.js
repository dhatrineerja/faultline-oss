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

const ranking = (r, points, but) =>
	points + (r.score == null ? 25 : Number(r.score)) / 25 + 1.5 * Math.log10(1 + Number(r.used_by || 0)) - 2 * but.length;

export function rank(catalogue, query) {
	const terms = searchTerms(query);
	if (!terms.length) return [];
	return catalogue.items
		.map((item) => ({ item, m: match(item, terms, query, catalogue.weight) }))
		.filter((x) => x.m)
		.map(({ item, m }) => {
			const r = item.row;
			const but = cautions(r);
			return { ...r, rank: ranking(r, m.points, but), why: reasons(r, m.where, m.matched, m.of), but };
		})
		.sort((a, b) => b.rank - a.rank);
}

// ---- Meaning-based search (opt-in) ----
// Each package has a vector (a list of numbers describing what it is for), made at build time. The
// browser turns the query into a vector the same way and finds the nearest packages. Those are
// merged with the word matches by reciprocal rank fusion: a package scores 1/(60 + position) in each
// list it appears in, and the sum decides the order. Nothing is tuned; 60 is the usual constant.

export const FUSION_K = 60;
export const MIN_SIMILARITY = 0.7; // junk queries top out near 0.68, real ones start near 0.77
const SEMANTIC_LIMIT = 50;

// vectors: Int8Array of names.length * dim (each vector scaled by 127); names: package per row
export function semanticIndex(names, vectors) {
	const dim = vectors.length / names.length;
	const at = new Map(names.map((n, i) => [n, i * dim]));
	return { dim, at, vectors };
}

// The packages closest in meaning to a query vector (unit length), best first
export function nearest(catalogue, index, queryVector, limit = SEMANTIC_LIMIT) {
	const out = [];
	for (const item of catalogue.items) {
		const base = index.at.get(item.row.package);
		if (base === undefined) continue;
		let dot = 0;
		for (let i = 0; i < index.dim; i++) dot += index.vectors[base + i] * queryVector[i];
		const similarity = dot / 127;
		if (similarity >= MIN_SIMILARITY) out.push({ item, similarity });
	}
	return out.sort((a, b) => b.similarity - a.similarity).slice(0, limit);
}

export function hybrid(catalogue, query, index, queryVector) {
	const words = rank(catalogue, query);
	const meaning = index && queryVector ? nearest(catalogue, index, queryVector) : [];
	if (!meaning.length) return words;
	const score = new Map();
	words.slice(0, SEMANTIC_LIMIT).forEach((r, i) => score.set(r.package, 1 / (FUSION_K + i)));
	meaning.forEach(({ item }, i) => {
		const name = item.row.package;
		score.set(name, (score.get(name) || 0) + 1 / (FUSION_K + i));
	});
	const byName = new Map(words.map((r) => [r.package, r]));
	const merged = [];
	for (const { item } of meaning) {
		const name = item.row.package;
		if (byName.has(name)) {
			byName.get(name).why.push('close in meaning to your search');
		} else {
			const r = item.row;
			const but = cautions(r);
			const why = ['close in meaning to your search', ...reasons(r, [], 0, 0).slice(1)];
			byName.set(name, { ...r, rank: 0, why, but });
		}
	}
	for (const name of score.keys()) merged.push(byName.get(name));
	// the word matches beyond the fused window keep their order, after everything fused
	const fused = new Set(score.keys());
	const rest = words.filter((r) => !fused.has(r.package));
	return [...merged.sort((a, b) => score.get(b.package) - score.get(a.package)), ...rest];
}
