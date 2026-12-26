// The site's map: menu, sections and next steps. See docs/design/usability-plan.md.
// site.test.mjs checks that every address here has a page and that every page can be reached.

export const repo = 'https://github.com/dhatrineerja/faultline-oss';

export const menu = [
	{ href: '/check/', label: 'Check my project', short: 'Check' },
	{
		href: '/search/',
		label: 'Find a package',
		short: 'Find',
		pages: [
			{ href: '/search/', label: 'Search by need' },
			{ href: '/packages/', label: 'All packages' }
		]
	},
	{ href: '/switches/', label: 'Replace a package', short: 'Replace' },
	{ href: '/teams/', label: 'For teams', short: 'Teams' },
	{
		href: '/overview/',
		label: 'Explore',
		short: 'Explore',
		pages: [
			{ href: '/overview/', label: 'Overview' },
			{ href: '/trends/', label: 'Trends' },
			{ href: '/needs-support/', label: 'Needs support' }
		]
	}
];

export const how = {
	href: '/about/',
	label: 'How it works',
	pages: [
		{ href: '/about/', label: 'The health score' },
		{ href: '/score/', label: 'Two scores' },
		{ href: '/record/', label: 'Forecast record' },
		{ href: '/data/', label: 'Data' },
		{ href: '/status/', label: 'Status' }
	]
};

export const mine = { href: '/my/', label: 'My packages' };

export const foot = [
	{ href: '/maintainers/', label: 'For maintainers' },
	{ href: '/about/', label: 'How it works' },
	{ href: '/data/', label: 'Data and licence' },
	{ href: '/privacy/', label: 'Privacy' },
	{ href: '/status/', label: 'Status' }
];

// Where each kind of visitor starts, shown on the home page.
export const starts = [
	{ href: '/check/', who: 'I have a project', what: 'See which of your packages are archived, quiet or at risk.' },
	{ href: '/search/', who: 'I am choosing a package', what: 'Describe the task. See what fits and what to be careful about.' },
	{ href: '/switches/', who: 'I need to replace one', what: 'See what other projects moved to.' },
	{ href: '/teams/', who: 'I look after many repos', what: 'One report for all of them, with a record you can share.' },
	{ href: '/maintainers/', who: 'I maintain a package', what: 'See what Faultline says about it, and correct it.' },
	{ href: '/overview/', who: 'I study open source', what: 'The whole picture, the trends and the data.' }
];

const step = {
	replace: { href: '/switches/', label: 'Replace a package', why: 'See what others moved to' },
	check: { href: '/check/', label: 'Check my project', why: 'Paste your requirements file' },
	teams: { href: '/teams/', label: 'Many repos?', why: 'Get one report for all of them' },
	find: { href: '/search/', label: 'Find a package', why: 'Describe what you need' },
	my: { href: '/my/', label: 'My packages', why: 'See what changed since last time' },
	action: { href: repo + '/blob/main/docs/action.md', label: 'Get told automatically', why: 'Add the GitHub Action' },
	tests: { href: '/score/', label: 'Can you trust the scores?', why: 'How they were tested, and where they fail' },
	data: { href: '/data/', label: 'Use the data', why: 'Download it under CC BY 4.0' }
};

const next = {
	'/check/': [step.replace, step.teams],
	'/my/': [step.check, step.action],
	'/search/': [step.replace, step.check],
	'/packages/': [step.find, step.check],
	'/switches/': [step.check, step.find],
	'/teams/': [step.replace, step.tests],
	'/overview/': [step.data, step.tests],
	'/trends/': [step.replace, step.data],
	'/needs-support/': [step.check, step.replace],
	'/maintainers/': [step.tests, step.replace],
	'/about/': [step.tests, step.data],
	'/score/': [step.check, step.data],
	'/record/': [step.tests, step.data]
};

const tidy = (path) => (path.endsWith('/') ? path : path + '/');

/** The section a page belongs to, or null (home, My packages, For maintainers). */
export function sectionOf(path) {
	const p = tidy(path);
	const holds = (s) => (s.pages ?? [s]).some((x) => p === x.href || (x.href === '/packages/' && p.startsWith(x.href)));
	return [...menu, how].find(holds) ?? null;
}

/** The tabs under the menu. A single package page has none: it is about that package. */
export function tabsOf(path) {
	const section = sectionOf(path);
	return section?.pages?.some((x) => x.href === tidy(path)) ? section.pages : [];
}

export const nextSteps = (path) => next[tidy(path)] ?? [];

/** Names that match what was typed: exact, then starting with it, then containing it. */
export function suggest(names, typed, most = 7) {
	const key = (s) => s.toLowerCase().replace(/[-_.\s]+/g, '-');
	const q = key(typed.trim());
	if (!q) return [];
	const rank = (n) => (n === q ? 0 : n.startsWith(q) ? 1 : n.includes(q) ? 2 : 3);
	return names
		.map((name) => ({ name, r: rank(key(name)) }))
		.filter((x) => x.r < 3)
		.sort((a, b) => a.r - b.r || a.name.length - b.name.length || a.name.localeCompare(b.name))
		.slice(0, most)
		.map((x) => x.name);
}

/** Days as people say them. */
export function ago(days) {
	if (days == null || days === '') return 'not known';
	const d = Number(days);
	if (d === 0) return 'today';
	const [n, unit] = d < 60 ? [d, 'day'] : d < 730 ? [Math.round(d / 30.4), 'month'] : [Math.round(d / 365.25), 'year'];
	return `${n} ${unit}${n === 1 ? '' : 's'} ago`;
}
