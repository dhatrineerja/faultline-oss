// Loads the meaning-based search on request: the package vectors made at build time, and a small
// open model (BAAI/bge-small-en-v1.5, 8-bit) that runs in the browser. Nothing you type is sent
// anywhere; the model files come from huggingface.co and are cached by the browser after the first
// time. Browser only: it is imported lazily, so ordinary visits never download any of it.
import { semanticIndex } from './search.js';

const MODEL = 'Xenova/bge-small-en-v1.5';

export async function loadSemantic(onProgress = () => {}) {
	const [{ pipeline, env }, names, bin] = await Promise.all([
		import('@huggingface/transformers'),
		fetch('/search/names.json').then((r) => {
			if (!r.ok) throw new Error('package vectors missing');
			return r.json();
		}),
		fetch('/search/vectors.bin').then((r) => {
			if (!r.ok) throw new Error('package vectors missing');
			return r.arrayBuffer();
		})
	]);
	env.allowLocalModels = false;
	const extractor = await pipeline('feature-extraction', MODEL, {
		dtype: 'q8',
		progress_callback: (p) => {
			if (p.status === 'progress' && p.total) onProgress(Math.round(p.progress));
		}
	});
	const index = semanticIndex(names, new Int8Array(bin));
	const embed = async (text) => Array.from((await extractor([text], { pooling: 'cls', normalize: true })).data);
	return { index, embed };
}
