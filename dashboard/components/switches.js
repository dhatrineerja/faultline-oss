// What people switched to: grouping and lookup for the Switches page.

export const key = (name) => String(name).trim().toLowerCase().replace(/[-_.]+/g, '-');

const yes = (v) => String(v) === 'true';

/** One entry per dropped package, the most dropped first. */
export function group(rows) {
	const found = new Map();
	for (const r of rows) {
		if (!found.has(r.package)) found.set(r.package, { package: r.package, known: yes(r.known), dropped_by: Number(r.dropped_by), to: [] });
		found.get(r.package).to.push({
			name: r.switched_to,
			tracked: yes(r.tracked),
			publishers: Number(r.publishers),
			recent: Number(r.recent),
			back: Number(r.back),
			score: r.score == null ? null : Number(r.score),
			caution: r.caution || null
		});
	}
	for (const g of found.values()) g.to.sort((a, b) => b.publishers - a.publishers || a.name.localeCompare(b.name));
	return [...found.values()].sort((a, b) => b.to[0].publishers - a.to[0].publishers || a.package.localeCompare(b.package));
}

/** Packages people left or moved to whose name contains the text. An exact name comes first. */
export function lookup(groups, text) {
	const q = key(text);
	if (!q) return [];
	const rank = (g) => (key(g.package) === q ? 0 : key(g.package).includes(q) ? 1 : 2);
	return groups
		.filter((g) => rank(g) < 2 || g.to.some((t) => key(t.name).includes(q)))
		.sort((a, b) => rank(a) - rank(b));
}

/** Switches that are mostly new: at least half of the publishers made them in the last 12 months. */
export function movingNow(groups, least = 8) {
	return groups
		.flatMap((g) => g.to.map((t) => ({ ...t, from: g.package })))
		.filter((t) => t.recent >= least && t.recent >= t.publishers / 2)
		.sort((a, b) => b.recent - a.recent);
}
