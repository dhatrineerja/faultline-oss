<script>
	import '@fontsource/poppins/500.css';
	import '@fontsource/poppins/600.css';
	import '@fontsource/dm-sans/400.css';
	import '@fontsource/dm-sans/500.css';
	import '@fontsource/dm-sans/700.css';
	import '@fontsource/jetbrains-mono/400.css';
	import '../app.css';
	import './faultline.css';
	import { page } from '$app/stores';
	import { EvidenceDefaultLayout } from '@evidence-dev/core-components';
	export let data;

	import LookUp from '../components/LookUp.svelte';
	import { menu, how, mine, foot, repo, sectionOf, tabsOf, nextSteps } from '../components/site.js';

	$: path = $page.url.pathname;
	$: section = sectionOf(path);
	$: tabs = tabsOf(path);
	$: steps = nextSteps(path);
	const here = (href, p) => (p.endsWith('/') ? p : p + '/') === href;
</script>

<EvidenceDefaultLayout
	{data}
	hideSidebar={true}
	hideHeader={true}
	hideBreadcrumbs={true}
	hideTOC={true}
	builtWithEvidence={false}
	neverShowQueries={true}
	maxWidth="1120px"
>
	<div slot="content" class="fl-shell">
		<header class="fl-top">
			<a class="fl-logo" href="/">Faultline</a>
			<div class="fl-tools">
				<LookUp />
				<a href={how.href} class:active={section === how}>{how.label}</a>
				<a href={mine.href} class="mine" class:active={here(mine.href, path)}>{mine.label}</a>
			</div>
			<nav aria-label="Main">
				<a href="/" class:active={path === '/'} aria-current={path === '/' ? 'page' : undefined}>Home</a>
				{#each menu as item}
					<a href={item.href} class:active={section === item} aria-current={here(item.href, path) ? 'page' : undefined}><span class="long">{item.label}</span><span class="short">{item.short}</span></a>
				{/each}
			</nav>
		</header>
		{#if tabs.length}
			<nav class="fl-tabs" aria-label={section.label}>
				{#each tabs as t}<a href={t.href} class:active={here(t.href, path)} aria-current={here(t.href, path) ? 'page' : undefined}>{t.label}</a>{/each}
			</nav>
		{/if}

		<main class="fl-main">
			<slot />
			{#if steps.length}
				<aside class="fl-next" aria-label="Next steps">
					{#each steps as s}<a href={s.href}><b>{s.label}</b><span>{s.why}</span></a>{/each}
				</aside>
			{/if}
		</main>

		<footer class="fl-foot">
			<nav aria-label="More">
				{#each foot as f}<a href={f.href}>{f.label}</a>{/each}
				<a href={repo}>Source code</a>
			</nav>
			<p>Package scores by Faultline (Dhatri Neerja), CC BY 4.0.</p>
			<p>
				Contains data derived from GitHub, PyPI, deps.dev (CC BY 4.0) and OSV (CC BY 4.0 for the
				PyPI and GitHub Advisory sources). <a href="/data/">Data and licence</a>
			</p>
		</footer>
	</div>
</EvidenceDefaultLayout>
