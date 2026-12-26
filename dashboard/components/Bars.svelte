<script>
	// Horizontal bars with a line for chance and, where known, the 95% range.
	export let data = [];
	export let highlight = [];
	export let chance = null;
	export let chanceLabel = 'a random list';
	export let digits = 1;
	export let percent = true;
	export let caption = '';
	const show = (v) => (percent ? (100 * v).toFixed(digits) + '%' : Number(v).toFixed(digits));
	const known = (v) => v !== null && v !== undefined && v !== '';
	$: rows = Array.from(data).map((r) => ({ name: r.name, value: Number(r.value), low: known(r.low) ? Number(r.low) : null, high: known(r.high) ? Number(r.high) : null }));
	$: top = Math.max(...rows.map((r) => r.high ?? r.value), chance ?? 0) * 1.05 || 1;
	const at = (v, t) => (100 * v) / t + '%';
</script>

<figure>
	{#if caption}<figcaption>{caption}</figcaption>{/if}
	<ul>
		{#each rows as r}
			<li title={`${r.name}: ${show(r.value)}${r.low == null ? '' : `, 95% range ${show(r.low)} to ${show(r.high)}`}`}>
				<span class="name">{r.name}</span>
				<span class="track">
					<span class="bar" class:on={highlight.includes(r.name)} style:width={at(r.value, top)}></span>
					{#if r.low != null}<span class="range" style:left={at(r.low, top)} style:width={at(r.high - r.low, top)}></span>{/if}
					{#if chance != null}<span class="chance" style:left={at(chance, top)}></span>{/if}
				</span>
				<span class="value">{show(r.value)}</span>
			</li>
		{/each}
	</ul>
	{#if chance != null || rows.some((r) => r.low != null)}
		<p class="key">
			{#if chance != null}<span><i class="dash"></i>{chanceLabel}: {show(chance)}</span>{/if}
			{#if rows.some((r) => r.low != null)}<span><i class="whisker"></i>95% range</span>{/if}
		</p>
	{/if}
</figure>

<style>
	figure { margin: 18px 0 26px; padding: 18px 20px; border: 1px solid var(--fl-line); border-radius: 14px; background: #fffcf0; }
	figcaption { font-weight: 500; margin-bottom: 12px; }
	ul { list-style: none; margin: 0; padding: 0; max-width: none; display: grid; gap: 10px; }
	li { display: grid; grid-template-columns: minmax(120px, 230px) 1fr 58px; gap: 12px; align-items: center; margin: 0; max-width: none; font-size: 14px; }
	.track { position: relative; height: 16px; }
	.bar { position: absolute; left: 0; top: 0; height: 16px; background: #bcd1de; border-radius: 0 4px 4px 0; }
	.bar.on { background: #3f6e8c; }
	.range { position: absolute; top: 7px; height: 2px; background: #3a2a1b; box-shadow: 0 0 0 1px #fffcf0; }
	.chance { position: absolute; top: -5px; bottom: -5px; border-left: 2px dashed #a8452e; }
	.value { text-align: right; font-variant-numeric: tabular-nums; }
	.key { display: flex; flex-wrap: wrap; gap: 18px; font-size: 13px; margin: 14px 0 0; }
	.key span { display: inline-flex; align-items: center; gap: 7px; }
	.dash { height: 14px; border-left: 2px dashed #a8452e; }
	.whisker { width: 18px; height: 2px; background: #3a2a1b; }
	@media (max-width: 600px) {
		li { grid-template-columns: 1fr 52px; }
		.name { grid-column: 1 / -1; margin-bottom: -6px; }
	}
</style>
