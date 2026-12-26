import test from 'node:test';
import assert from 'node:assert/strict';
import { group, lookup, movingNow } from './switches.js';

const row = (from, to, publishers, recent = 0, more = {}) => ({ package: from, switched_to: to, publishers, recent, dropped_by: 99, back: 0, known: 'false', tracked: 'true', ...more });
const groups = group([
	row('toml', 'tomli-w', 31, 8),
	row('toml', 'tomli', 110, 19),
	row('tomli-w', 'tomlkit', 14, 8, { known: 'true' }),
	row('httpx', 'httpx2', 310, 310),
	row('Py_Old', 'toml', 9, 3)
]);

test('one entry per package, the biggest move first', () => {
	assert.deepEqual(groups.map((g) => g.package), ['httpx', 'toml', 'tomli-w', 'Py_Old']);
	assert.deepEqual(groups[1].to.map((t) => t.name), ['tomli', 'tomli-w']);
	assert.equal(groups[2].known, true);
});

test('lookup: exact name first, then names left, then names moved to', () => {
	assert.deepEqual(lookup(groups, 'TOMLI.W').map((g) => g.package), ['tomli-w', 'toml']);
	assert.deepEqual(lookup(groups, 'toml').map((g) => g.package), ['toml', 'tomli-w', 'Py_Old']);
	assert.deepEqual(lookup(groups, 'py-old').map((g) => g.package), ['Py_Old']);
	assert.deepEqual(lookup(groups, '  '), []);
});

test('moving now needs enough publishers, and most of them recent', () => {
	assert.deepEqual(movingNow(groups).map((t) => [t.from, t.name]), [['httpx', 'httpx2'], ['tomli-w', 'tomlkit']]);
});
