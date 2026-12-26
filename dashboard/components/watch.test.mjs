import { test } from 'node:test';
import assert from 'node:assert/strict';
import { recall, remember, listed, add, drop, opml } from './watch.js';

const fake = () => {
	const m = new Map();
	return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v), removeItem: (k) => m.delete(k) };
};

test('a list is remembered, and an empty one is forgotten', () => {
	const s = fake();
	assert.equal(recall(s), '');
	remember(s, ['httpx', 'six']);
	assert.equal(recall(s), 'httpx\nsix');
	remember(s, []);
	assert.equal(recall(s), '');
});

test('one package can be added and dropped without touching the rest', () => {
	const s = fake();
	assert.deepEqual(listed(s), []);
	add(s, 'httpx');
	add(s, 'six');
	add(s, 'six');
	assert.deepEqual(listed(s), ['httpx', 'six']);
	drop(s, 'httpx');
	assert.deepEqual(listed(s), ['six']);
});

test('blocked storage does not break the page', () => {
	const blocked = { getItem() { throw new Error(); }, setItem() { throw new Error(); }, removeItem() { throw new Error(); } };
	assert.equal(recall(blocked), '');
	assert.equal(remember(blocked, ['six']), false);
});

test('the feed list has one feed per package and is safe XML', () => {
	const text = opml(['six', 'a"<b'], 'https://x.test');
	assert.match(text, /xmlUrl="https:\/\/x\.test\/feeds\/six\.xml"/);
	assert.equal(text.match(/<outline /g).length, 2);
	assert.ok(!text.includes('a"<b'));
});
