// Keeping a list the same in the browser and in the account. No network here; see account.js.

const KEY = 'faultline-synced';

/** What the account and this browser agreed on last time: { user, names }, or null if signed out. */
export function lastSync(storage) {
	try {
		return JSON.parse(storage.getItem(KEY));
	} catch {
		return null;
	}
}

export function setLastSync(storage, value) {
	try {
		if (value) storage.setItem(KEY, JSON.stringify(value));
		else storage.removeItem(KEY);
	} catch {
		// blocked storage: the next visit compares from scratch, which only adds
	}
}

/**
 * One list from two. `base` is what both sides had last time, so a package missing from one side
 * was removed there, and is removed here too instead of coming back.
 * Only tracked packages go to the account: a pasted list can hold a company's private names.
 */
export function merge(local, remote, base, tracked) {
	const had = new Set(base);
	const here = local.filter((n) => tracked.has(n));
	const inHere = new Set(here);
	const inThere = new Set(remote);
	const keep = (n) => (inHere.has(n) && inThere.has(n)) || !had.has(n);
	const names = [...new Set([...here, ...remote])].filter(keep);
	const wanted = new Set(names);
	return {
		names, // what the account holds afterwards
		local: [...names, ...local.filter((n) => !tracked.has(n))], // the browser also keeps the rest
		add: names.filter((n) => !inThere.has(n)),
		remove: remote.filter((n) => !wanted.has(n))
	};
}
