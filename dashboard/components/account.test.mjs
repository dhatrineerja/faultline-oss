import test from 'node:test';
import assert from 'node:assert/strict';
import { url, key } from './account-config.js';
import { merge, lastSync, setLastSync } from './sync.js';

const tracked = new Set(['a', 'b', 'c', 'd', 'e']);

test('the file every visitor downloads holds no secret key', () => {
	assert.ok(!/secret/i.test(key), 'this is a secret key: revoke it in Supabase and use the publishable one');
	if (key.startsWith('ey')) assert.equal(JSON.parse(atob(key.split('.')[1])).role, 'anon');
	if (url) assert.match(url, /^https:\/\/[a-z0-9]+\.supabase\.co$/);
	assert.equal(Boolean(url), Boolean(key));
});

test('first sign-in joins both lists', () => {
	assert.deepEqual(merge(['a', 'b'], ['b', 'c'], [], tracked), { names: ['a', 'b', 'c'], local: ['a', 'b', 'c'], add: ['a'], remove: [] });
});

test('something removed on another device does not come back', () => {
	assert.deepEqual(merge(['a', 'b'], ['a'], ['a', 'b'], tracked), { names: ['a'], local: ['a'], add: [], remove: [] });
});

test('something removed here is removed from the account', () => {
	assert.deepEqual(merge(['a'], ['a', 'b'], ['a', 'b'], tracked), { names: ['a'], local: ['a'], add: [], remove: ['b'] });
});

test('changes on both sides since last time are all kept', () => {
	const r = merge(['a', 'c', 'd'], ['b', 'c', 'e'], ['a', 'b', 'c'], tracked); // here: -b +d, there: -a +e
	assert.deepEqual(r.names.sort(), ['c', 'd', 'e']);
	assert.deepEqual([r.add, r.remove], [['d'], ['b']]);
});

test('a name Faultline does not track never goes to the account', () => {
	const r = merge(['a', 'acme-internal'], [], [], tracked);
	assert.deepEqual([r.add, r.names, r.local], [['a'], ['a'], ['a', 'acme-internal']]);
});

test('broken or blocked storage reads as signed out', () => {
	assert.equal(lastSync({ getItem: () => '{oops' }), null);
	assert.equal(lastSync({ getItem: () => null }), null);
	setLastSync({ setItem() { throw new Error(); } }, { user: 'u', names: [] });
});
