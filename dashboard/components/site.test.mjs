import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { menu, how, mine, foot, starts, sectionOf, tabsOf, nextSteps, suggest, ago } from './site.js';

const pages = fileURLToPath(new URL('../pages/', import.meta.url));
const hasPage = (href) => existsSync(`${pages}${href.slice(1, -1)}.md`) || existsSync(`${pages}${href.slice(1)}index.md`);
const all = [...menu, ...menu.flatMap((m) => m.pages ?? []), how, ...how.pages, mine, ...foot, ...starts];

test('every address has a page', () => {
	const steps = all.flatMap((x) => nextSteps(x.href)).filter((x) => x.href.startsWith('/'));
	for (const { href } of [...all, ...steps]) assert.ok(hasPage(href), href + ' has no page');
});

test('every page can be reached from the menu or the bottom of the page', () => {
	const linked = new Set(all.map((x) => x.href));
	const files = readdirSync(pages).filter((f) => f.endsWith('.md') && f !== 'index.md');
	for (const f of files) assert.ok(linked.has(`/${f.slice(0, -3)}/`), f + ' is not linked');
});

test('the menu stays short', () => assert.ok(menu.length <= 5));

test('sections and tabs', () => {
	assert.equal(sectionOf('/packages/six/').label, 'Find a package');
	assert.deepEqual(tabsOf('/packages/six/'), []);
	assert.equal(tabsOf('/trends').length, 3);
	assert.equal(sectionOf('/record/').label, 'How it works');
	assert.equal(sectionOf('/'), null);
	assert.deepEqual(tabsOf('/check/'), []);
});

test('look-up: exact name first, spelling variants allowed', () => {
	const names = ['requests-toolbelt', 'requests', 'aiohttp', 'types-requests', 'typing_extensions'];
	assert.deepEqual(suggest(names, 'Requests'), ['requests', 'requests-toolbelt', 'types-requests']);
	assert.deepEqual(suggest(names, 'typing ext'), ['typing_extensions']);
	assert.deepEqual(suggest(names, ' '), []);
});

test('days as people say them', () => {
	assert.deepEqual([null, 0, 1, 59, 90, 729, 1162].map(ago), ['not known', 'today', '1 day ago', '59 days ago', '3 months ago', '24 months ago', '3 years ago']);
});

test('every link written in a page or component leads to a page', () => {
	const root = fileURLToPath(new URL('../', import.meta.url));
	const files = ['pages', 'components'].flatMap((d) => readdirSync(root + d, { recursive: true }).map((f) => `${root}${d}/${f}`)).filter((f) => /\.(md|svelte)$/.test(f));
	const made = /^\/(all-changes\.xml|feeds\/|search\/names)/; // written at build time
	for (const f of files)
		for (const [, a, b] of readFileSync(f, 'utf8').matchAll(/href=["'](\/[^"'{}]*)["']|\]\((\/[^)]*)\)/g)) {
			const href = (a ?? b).replace(/[?#].*$/, '');
			if (href !== '/' && !made.test(href)) assert.ok(hasPage(href), `${f} links to ${href}`);
		}
});
