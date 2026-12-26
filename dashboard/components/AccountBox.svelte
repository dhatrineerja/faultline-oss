<script>
	// Sign-in on My packages. Everything on the site works without it.
	import { createEventDispatcher, onMount } from 'svelte';
	const tell = createEventDispatcher();
	let state = 'loading'; // loading, out, in
	let who = '';
	let busy = false;
	let sure = false;
	let stuck = false; // signing out failed because the list could not be saved
	let problem = '';
	let account;

	async function attempt(work, otherwise) {
		busy = true;
		problem = '';
		try {
			await work();
		} catch (e) {
			problem = `${otherwise} ${e.message}`;
		}
		busy = false;
		tell('changed');
	}

	export const again = () => state === 'in' && attempt(account.sync, 'Your list is safe in this browser but could not be saved to your account:');

	onMount(() =>
		attempt(async () => {
			// GitHub or Supabase puts a refusal in the address
			const refused = new URLSearchParams(window.location.search).get('error_description');
			try {
				account = await import('./account.js');
				const me = await account.user();
				who = me?.user_metadata?.user_name ?? '';
				state = me ? 'in' : 'out';
			} catch (e) {
				state = 'out';
				throw e;
			}
			if (refused && state === 'out') throw new Error(refused);
		}, 'Sign-in did not work just now. Your list in this browser is not affected.').then(again)
	);

	const signIn = () => attempt(account.signIn, 'Sign-in could not start.');
	const signOut = () =>
		attempt(async () => {
			stuck = true;
			await account.signOut();
			state = 'out';
			stuck = false;
		}, 'You are still signed in, because your list could not be saved first:');
	const leave = () =>
		attempt(async () => {
			await account.signOutAnyway();
			state = 'out';
			stuck = false;
		}, 'Signing out did not work:');
	const remove = () =>
		attempt(async () => {
			await account.deleteAccount();
			state = 'out';
			sure = false;
		}, 'Your account was not deleted:');
</script>

<div class="box" aria-live="polite">
	{#if state === 'in'}
		<p><b>Signed in{who ? ' as ' + who : ''}.</b> {busy ? 'Saving your list…' : problem ? '' : 'Your list is on every device you sign in on.'}</p>
		<div class="actions">
			<button type="button" disabled={busy} on:click={signOut}>Sign out</button>
			{#if sure}
				<span>Delete your account and the list in it? This cannot be undone.</span>
				<button type="button" class="danger" disabled={busy} on:click={remove}>Yes, delete it</button>
				<button type="button" on:click={() => (sure = false)}>Keep it</button>
			{:else}
				<button type="button" class="quiet" disabled={busy} on:click={() => (sure = true)}>Delete my account</button>
			{/if}
		</div>
		{#if stuck && problem && !busy}<p><button type="button" on:click={leave}>Sign out and keep the list in this browser</button></p>{/if}
		<p class="fl-note">Signing out clears the list from this browser. It stays in your account.</p>
	{:else if state === 'loading'}
		<p>Checking whether you are signed in…</p>
	{:else}
		<p>Want this list on your other devices too? It is optional; everything works without it.</p>
		<div class="actions"><button type="button" disabled={busy || !account} on:click={signIn}>Sign in with GitHub</button></div>
		<p class="fl-note">We never see your password and get no access to your code. <a href="/privacy/">What is stored</a></p>
	{/if}
	{#if problem}<p class="problem" role="alert">{problem}</p>{/if}
</div>

<style>
	.box { padding: 16px 20px; margin: 18px 0; border: 1px solid var(--fl-line); border-radius: 12px; background: var(--fl-panel); }
	.box p { margin: 0 0 10px; }
	.box p:last-child { margin: 10px 0 0; }
	.actions { align-items: center; }
	.quiet { border-color: transparent; text-decoration: underline; }
	.danger { background: var(--fl-brick); border-color: var(--fl-brick); color: var(--fl-vanilla); }
	button:disabled { opacity: 0.6; cursor: default; }
	.problem { color: var(--fl-brick); }
</style>
