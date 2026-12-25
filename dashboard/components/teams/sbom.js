// Reading a software bill of materials: CycloneDX JSON, SPDX 2 JSON (also as GitHub exports it)
// and SPDX 3 JSON. Only PyPI packages are used; everything else is counted, so the report can
// say what it did not look at.

const PYPI = /^pkg:pypi\/([^@?#]+)(?:@([^?#]+))?/i;

function decode(text) {
	try {
		return decodeURIComponent(text);
	} catch {
		return text;
	}
}

const fromPurl = (purl, version) => {
	const m = String(purl ?? '').match(PYPI);
	if (!m) return null;
	const v = m[2] ? decode(m[2]) : String(version ?? '').trim();
	// GitHub puts a range such as ">= 2.0" here when the project does not pin; that is no version
	return { name: decode(m[1]), version: /^v?\d[\w.!+-]*$/i.test(v) ? v : null };
};

const list = (v) => (Array.isArray(v) ? v : []);

// Every component as {purl, version}, nested ones included
const cyclonedx = (components) =>
	list(components).flatMap((c) => [...(c.type === 'file' ? [] : [{ purl: c.purl, version: c.version }]), ...cyclonedx(c.components)]);

function spdx2(doc) {
	const described = new Set([
		...list(doc.documentDescribes),
		...list(doc.relationships)
			.filter((r) => r.relationshipType === 'DESCRIBES')
			.map((r) => r.relatedSpdxElement)
	]);
	// a single described package is the product itself, not something it depends on
	const root = described.size === 1 && doc.packages.length > 1 ? [...described][0] : null;
	return doc.packages
		.filter((p) => p.SPDXID !== root || root === null)
		.map((p) => ({ purl: list(p.externalRefs).find((r) => r.referenceType === 'purl')?.referenceLocator, version: p.versionInfo }));
}

function spdx3(graph) {
	const roots = new Set(graph.filter((e) => e.type === 'software_Sbom' || e.type === 'SpdxDocument').flatMap((e) => list(e.rootElement)));
	const packages = graph.filter((e) => e.type === 'software_Package');
	const root = packages.filter((p) => roots.has(p.spdxId));
	return packages
		.filter((p) => !(root.length === 1 && packages.length > 1 && p === root[0]))
		.map((p) => ({
			purl: p.software_packageUrl ?? list(p.externalIdentifier).find((x) => x.externalIdentifierType === 'packageUrl')?.identifier,
			version: p.software_packageVersion
		}));
}

/** {packages: [{name, version}], others: how many entries are not PyPI packages}. */
export function parseSbom(text) {
	let doc;
	try {
		doc = JSON.parse(text.replace(/^\uFEFF/, ''));
	} catch {
		throw new Error('is not valid JSON');
	}
	doc = doc?.sbom ?? doc; // GitHub's API wraps the document
	let entries;
	if (doc?.bomFormat === 'CycloneDX') entries = cyclonedx(doc.components);
	else if (doc?.spdxVersion && Array.isArray(doc.packages)) entries = spdx2(doc);
	else if (Array.isArray(doc?.['@graph'])) entries = spdx3(doc['@graph']);
	else throw new Error('is not a CycloneDX or SPDX file');
	const packages = entries.map((e) => fromPurl(e.purl, e.version)).filter(Boolean);
	return { packages, others: entries.length - packages.length };
}

/** In a folder there are many .json files; only these names are taken for an SBOM. */
export const looksLikeSbom = (filename) => /(^|[._-])s?bom([._-].*)?\.json$|\.(cdx|spdx)\.json$/i.test(filename);
