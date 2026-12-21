import { test } from 'node:test';
import assert from 'node:assert/strict';
import { prepare, rank } from './search.js';

const row = (package_, summary, extra = {}) => ({ package: package_, summary, keywords: '', score: 50, used_by: 1, days: 30, ...extra });
const catalogue = prepare([
	row('pypdf', 'A pure-python PDF library'),
	row('python-dotenv', 'Read key-value pairs from a .env file'),
	row('orjson', 'Fast, correct JSON library'),
	row('fastjsonschema', 'Fastest implementation of JSON schema'),
	row('sqlmodel', 'SQL databases in Python'),
	row('peewee', 'a little orm'),
	...Array.from({ length: 60 }, (_, i) => row('filler' + i, 'Read and write files, fast ' + i))
]);

test('a rare word counts for more than an everyday one', () => {
	assert.equal(rank(catalogue, 'pdf')[0].package, 'pypdf');
});

test('the start of a long name is not a name match', () => {
	const top = rank(catalogue, 'fast json').map((r) => r.package);
	assert.ok(top.indexOf('orjson') < top.indexOf('fastjsonschema'));
});

test('a package that matches one of the important words still shows up, and says so', () => {
	const found = rank(catalogue, 'database orm');
	assert.deepEqual(found.map((r) => r.package).slice(0, 2).sort(), ['peewee', 'sqlmodel']);
	assert.ok(found.find((r) => r.package === 'peewee').why.some((w) => w.includes('1 of your 2 words')));
});

test('filler words are ignored and an exact name wins', () => {
	assert.equal(rank(catalogue, 'using the simple').length, 0);
	assert.equal(rank(catalogue, 'orjson')[0].package, 'orjson');
});

test('warnings count against a package', () => {
	const c = prepare([row('a-lib', 'a thing', { is_archived: 'true' }), row('b-lib', 'a thing')]);
	assert.deepEqual(rank(c, 'thing').map((r) => r.package), ['b-lib', 'a-lib']);
});

// ---- meaning-based search, with small made-up vectors (the real model is not needed to test the merge)
import { hybrid, nearest, semanticIndex } from './search.js';

const unit = (...v) => { const n = Math.hypot(...v); return v.map((x) => x / n); };
const scaled = (v) => v.map((x) => Math.round(x * 127));
const meaningCatalogue = prepare([
	row('celery', 'Distributed task execution'),
	row('kombu', 'Messaging library for Python'),
	row('pika', 'Pure-Python AMQP client'),
	...Array.from({ length: 30 }, (_, i) => row('filler' + i, 'Reads and writes files ' + i))
]);
const names = meaningCatalogue.items.map((i) => i.row.package);
const vectorFor = (n) => (n === 'celery' ? unit(1, 0.1) : n === 'kombu' ? unit(0.9, 0.5) : unit(0, 1));
const index = semanticIndex(names, Int8Array.from(names.flatMap((n) => scaled(vectorFor(n)))));
const queryVector = unit(1, 0.05);

test('nearest finds the packages closest in meaning and ignores far ones', () => {
	const found = nearest(meaningCatalogue, index, queryVector).map((x) => x.item.row.package);
	assert.deepEqual(found.slice(0, 2), ['celery', 'kombu']);
	assert.ok(!found.includes('filler0'));
});

test('a package with no word match is found by meaning, and says so', () => {
	assert.equal(rank(meaningCatalogue, 'message queue').length, 0);
	const found = hybrid(meaningCatalogue, 'message queue', index, queryVector);
	assert.equal(found[0].package, 'celery');
	assert.ok(found[0].why[0].includes('close in meaning'));
});

test('a package found both ways ranks above one found one way', () => {
	const both = prepare([row('a', 'message queue client'), row('b', 'unrelated'), row('c', 'something else')]);
	const ix = semanticIndex(['a', 'b', 'c'], Int8Array.from([...scaled(unit(1, 0.2)), ...scaled(unit(1, 0.05)), ...scaled(unit(0, 1))]));
	const found = hybrid(both, 'message queue', ix, unit(1, 0.1)).map((r) => r.package);
	assert.equal(found[0], 'a');
	assert.ok(found.includes('b'));
	assert.ok(!found.includes('c'));
});

test('with no vector the result is the plain word search', () => {
	assert.deepEqual(hybrid(catalogue, 'pdf', null, null).map((r) => r.package), rank(catalogue, 'pdf').map((r) => r.package));
});
