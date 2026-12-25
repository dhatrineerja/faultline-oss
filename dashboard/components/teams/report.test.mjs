import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseFile, mergePackages, buildReport, problemsOf, toCsv, toRecord } from './report.js';

test('requirements.txt', () => {
	const text = 'requests==2.31.0\nflask>=2  # web\n-r other.txt\nuvicorn[standard]==0.30.1 ; python_version > "3.8"\nnumpy\nhttps://example.com/x.whl\n';
	assert.deepEqual(parseFile('requirements.txt', text), [
		{ name: 'requests', version: '2.31.0' },
		{ name: 'flask', version: null },
		{ name: 'uvicorn', version: '0.30.1' },
		{ name: 'numpy', version: null }
	]);
});

test('pyproject: PEP 621, with extras that contain a bracket, and poetry', () => {
	const text = '[project]\nname = "app"\ndependencies = [\n  "httpx[http2]>=0.27",\n  \'click==8.1.7\',\n]\n[tool.other]\nx = ["nope"]\n';
	assert.deepEqual(parseFile('pyproject.toml', text), [
		{ name: 'httpx', version: null },
		{ name: 'click', version: '8.1.7' }
	]);
	const poetry = '[tool.poetry.dependencies]\npython = "^3.11"\ndjango = "^5.0"\n[tool.poetry.group.dev.dependencies]\npytest = "*"\n[tool.black]\nline-length = 100\n';
	assert.deepEqual(parseFile('pyproject.toml', poetry).map((p) => p.name), ['django', 'pytest']);
});

test('lock files, without the project itself', () => {
	const text = '[[package]]\nname = "app"\nversion = "0.1"\nsource = { editable = "." }\n\n[[package]]\nname = "six"\nversion = "1.16.0"\nsource = { registry = "https://pypi.org/simple" }\n';
	assert.deepEqual(parseFile('uv.lock', text), [{ name: 'six', version: '1.16.0' }]);
});

test('a pinned version wins when files are merged', () => {
	assert.deepEqual(mergePackages([[{ name: 'Six', version: null }], [{ name: 'six', version: '1.16.0' }]]), [{ name: 'six', version: '1.16.0' }]);
});

test('possibly stable silences activity warnings but not hard facts', () => {
	const quiet = { score: 20, status: 'dormant', days: 900, possibly_stable: 'true' };
	assert.deepEqual(problemsOf(quiet), []);
	assert.equal(problemsOf({ ...quiet, licence_flags: 'x' }).length, 1);
});

test('report ranks by severity times the number of repos, and counts coverage', () => {
	const rows = [
		{ package: 'old', score: 10, status: 'scored', days: 900 },
		{ package: 'gone', score: 50, is_archived: 'true' },
		{ package: 'fine', score: 80, status: 'scored', days: 10 }
	];
	const p = (name) => ({ name, version: null });
	const r = buildReport(
		[
			{ name: 'a', packages: [p('old'), p('gone'), p('private-thing')] },
			{ name: 'b', packages: [p('old'), p('fine')] }
		],
		rows
	);
	assert.deepEqual(r.worth.map((t) => [t.package, t.priority]), [['old', 12], ['gone', 5]]);
	assert.equal(r.total, 4);
	assert.deepEqual(r.untracked, ['private-thing']);
	assert.equal(r.median, 50);
	assert.deepEqual(r.perRepo.map((x) => [x.name, x.worth, x.worst]), [['a', 2, 'old'], ['b', 1, 'old']]);
});

test('csv cannot start a spreadsheet formula', () => {
	const csv = toCsv({ tracked: [], others: [{ name: '=cmd', repos: [], versions: [] }] });
	assert.match(csv, /\n'=cmd,/);
});

test('pyproject: optional groups and dependency groups count too', () => {
	const text = '[project]\nname = "app"\ndependencies = ["httpx"]\n[project.optional-dependencies]\ndev = [\n  "pytest>=8",\n  "ruff",\n]\ndocs = ["mkdocs"]\n[dependency-groups]\nlint = ["mypy==1.10"]\n[tool.x]\nnope = ["no"]\n';
	assert.deepEqual(parseFile('pyproject.toml', text).map((p) => p.name), ['httpx', 'pytest', 'ruff', 'mkdocs', 'mypy']);
});

test('two pinned versions of one package are both kept', () => {
	const six = (version) => ({ name: 'six', version });
	assert.deepEqual(mergePackages([[six('1.15.0'), six(null)], [six('1.16.0'), six('1.15.0')]]), [six('1.15.0'), six('1.16.0')]);
});

test('the record never reads "not looked up" as "no advisories"', () => {
	const projects = [{ name: 'api', others: 3, files: [{ name: 'sbom.json', sha256: 'ab' }], packages: [{ name: 'Six', version: '1.0' }, { name: 'six', version: '2.0' }, { name: 'ours', version: '9' }] }];
	const report = buildReport(projects, [{ package: 'six', score: 80, days: 10, is_archived: 'false' }]);
	const asked = [{ name: 'six', version: '1.0' }, { name: 'six', version: '2.0' }];
	const make = (advisories) => toRecord({ projects, report, advisories, meta: { as_of: '2026-12-25' }, madeAt: 'now' });

	assert.equal(make(null).advisory_lookup, null);
	assert.deepEqual(make(null).components[0].versions.map((v) => v.advisories), [null, null]);
	assert.equal(make({ error: 'x' }).advisory_lookup, null);

	const record = make({ at: 'then', asked, found: [{ name: 'six', version: '1.0', ids: ['GHSA-1'] }] });
	assert.deepEqual(record.components[0].versions, [{ version: '1.0', advisories: ['GHSA-1'] }, { version: '2.0', advisories: [] }]);
	assert.deepEqual(record.components[1].versions, [{ version: '9', advisories: null }]);
	assert.equal(record.components[0].not_active_on_pypi, null); // unknown stays unknown
	assert.equal(record.inputs[0].entries_not_from_pypi, 3);
	assert.equal(record.inputs[0].pypi_packages, 2);

	const csv = toCsv(report, { advisories: { asked, found: [] }, madeAt: 'now' });
	assert.match(csv, /1\.0: none listed; 2\.0: none listed/);
	assert.match(csv, /ours,.*9: not looked up/);
});
