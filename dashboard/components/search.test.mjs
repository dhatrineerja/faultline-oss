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
