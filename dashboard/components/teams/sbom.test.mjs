import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseSbom, looksLikeSbom } from './sbom.js';

test('CycloneDX: nested components, and other ecosystems are counted, not dropped silently', () => {
	const doc = {
		bomFormat: 'CycloneDX',
		metadata: { component: { name: 'app', purl: 'pkg:pypi/app@1.0' } },
		components: [
			{ type: 'library', purl: 'pkg:pypi/requests@2.31.0', components: [{ purl: 'pkg:pypi/torch@2.1.0%2Bcpu?arch=x#y' }] },
			{ type: 'library', purl: 'pkg:npm/%40scope/left-pad@1.0.0' },
			{ type: 'library', name: 'no-purl' },
			{ type: 'file', name: 'a.txt' }
		]
	};
	assert.deepEqual(parseSbom(JSON.stringify(doc)), {
		packages: [
			{ name: 'requests', version: '2.31.0' },
			{ name: 'torch', version: '2.1.0+cpu' }
		],
		others: 2
	});
});

const ref = (purl) => [{ referenceCategory: 'PACKAGE-MANAGER', referenceType: 'purl', referenceLocator: purl }];

test('SPDX 2 as GitHub exports it, without the product itself', () => {
	const doc = {
		sbom: {
			spdxVersion: 'SPDX-2.3',
			packages: [
				{ SPDXID: 'SPDXRef-root', versionInfo: '1', externalRefs: ref('pkg:pypi/app@1') },
				{ SPDXID: 'SPDXRef-a', versionInfo: '1.16.0', externalRefs: ref('pkg:pypi/six') },
				{ SPDXID: 'SPDXRef-b', versionInfo: '4', externalRefs: ref('pkg:githubactions/actions/checkout@4') }
			],
			relationships: [{ relationshipType: 'DESCRIBES', spdxElementId: 'SPDXRef-DOCUMENT', relatedSpdxElement: 'SPDXRef-root' }]
		}
	};
	assert.deepEqual(parseSbom(JSON.stringify(doc)), { packages: [{ name: 'six', version: '1.16.0' }], others: 1 });
});

test('a version range is not a version', () => {
	for (const versionInfo of ['>= 2.0', '>= 1.0,< 2.0', '~= 1.4', '1.*', 'NOASSERTION', '']) {
		const doc = { spdxVersion: 'SPDX-2.3', packages: [{ SPDXID: 'a', versionInfo, externalRefs: ref('pkg:pypi/six') }] };
		assert.deepEqual(parseSbom(JSON.stringify(doc)).packages, [{ name: 'six', version: null }], versionInfo);
	}
});

test('SPDX 3', () => {
	const doc = {
		'@graph': [
			{ type: 'software_Sbom', rootElement: ['r'] },
			{ type: 'software_Package', spdxId: 'r', software_packageUrl: 'pkg:pypi/app@1' },
			{ type: 'software_Package', spdxId: 'x', software_packageVersion: '3.0', externalIdentifier: [{ externalIdentifierType: 'packageUrl', identifier: 'pkg:pypi/flask' }] }
		]
	};
	assert.deepEqual(parseSbom(JSON.stringify(doc)), { packages: [{ name: 'flask', version: '3.0' }], others: 0 });
});

test('anything else is refused with a reason', () => {
	assert.throws(() => parseSbom('{'), /not valid JSON/);
	assert.throws(() => parseSbom('{"name": "app"}'), /not a CycloneDX or SPDX/);
	assert.throws(() => parseSbom('null'), /not a CycloneDX or SPDX/);
});

test('which files in a folder are taken for an SBOM', () => {
	for (const yes of ['bom.json', 'sbom.json', 'app.cdx.json', 'app.spdx.json', 'my-sbom.json', 'sbom-prod.json']) assert.ok(looksLikeSbom(yes), yes);
	for (const no of ['package.json', 'bombay.json', 'tsconfig.json', 'sbom.txt']) assert.ok(!looksLikeSbom(no), no);
});
