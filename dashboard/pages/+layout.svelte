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

	const nav = [
		{ href: '/', label: 'Home' },
		{ href: '/check/', label: 'Check my project' },
		{ href: '/switches/', label: 'Switches' },
		{ href: '/search/', label: 'Search' },
		{ href: '/teams/', label: 'For teams' },
		{ href: '/packages/', label: 'Packages' },
		{ href: '/overview/', label: 'Overview' },
		{ href: '/trends/', label: 'Trends' },
		{ href: '/needs-support/', label: 'Needs support' },
		{ href: '/about/', label: 'How it works' },
		{ href: '/data/', label: 'Data' },
		{ href: '/status/', label: 'Status' }
	];

	$: path = $page.url.pathname;
	$: path = $page.url.pathname;
	const isActive = (href, p) => (href === '/' ? p === '/' : p.startsWith(href));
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
			<nav aria-label="Main">
				{#each nav as item}
					<a href={item.href} class:active={isActive(item.href, path)}>{item.label}</a>
				{/each}
			</nav>
		</header>

		<main class="fl-main"><slot /></main>

		<footer class="fl-foot">
			<p>Package scores by Faultline (Dhatri Neerja), CC BY 4.0.</p>
			<p>
				Contains data derived from GitHub, PyPI, deps.dev (CC BY 4.0) and OSV (CC BY 4.0 for the
				PyPI and GitHub Advisory sources). <a href="/data/">Data and licence</a>
			</p>
		</footer>
	</div>
</EvidenceDefaultLayout>
