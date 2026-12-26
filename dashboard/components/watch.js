// A watch list without an account: the list stays in the visitor's browser.

const KEY = 'faultline-packages';

/** Storage can be blocked or full; then the page simply does not remember. */
export function recall(storage) {
	try {
		return storage.getItem(KEY) ?? '';
	} catch {
		return '';
	}
}

export function remember(storage, names) {
	try {
		if (names.length) storage.setItem(KEY, names.join('\n'));
		else storage.removeItem(KEY);
		return true;
	} catch {
		return false;
	}
}

/** The remembered list, as names. */
export const listed = (storage) => recall(storage).split('\n').filter(Boolean);

export function add(storage, name) {
	const names = listed(storage);
	return names.includes(name) || remember(storage, [...names, name]);
}

export const drop = (storage, name) => remember(storage, listed(storage).filter((n) => n !== name));

const xml = (s) => String(s).replace(/[<>&"']/g, (c) => `&#${c.charCodeAt(0)};`);

/** One file that adds the feed of every package to a feed reader. */
export function opml(packages, site) {
	const lines = packages.map((p) => `    <outline type="rss" text="${xml(p)}" title="${xml(p)}" xmlUrl="${xml(`${site}/feeds/${p}.xml`)}" htmlUrl="${xml(`${site}/packages/${p}/`)}"/>`);
	return `<?xml version="1.0" encoding="utf-8"?>\n<opml version="2.0">\n  <head><title>My packages on Faultline</title></head>\n  <body>\n${lines.join('\n')}\n  </body>\n</opml>\n`;
}
