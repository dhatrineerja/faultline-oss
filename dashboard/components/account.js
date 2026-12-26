// Sign-in and the synced list. Loaded only when sign-in is switched on and someone needs it.
import { createClient } from '@supabase/supabase-js';
import { url, key } from './account-config.js';
import { listed, remember } from './watch.js';
import { lastSync, setLastSync, merge } from './sync.js';

const db = createClient(url, key, { auth: { flowType: 'pkce', detectSessionInUrl: true, persistSession: true } });

const fail = (error) => {
	if (error) throw new Error(error.message);
};

/** The signed-in user, or null. Also finishes a sign-in that has just come back from GitHub. */
export async function user() {
	const { data, error } = await db.auth.getSession();
	fail(error);
	return data.session?.user ?? null;
}

export async function signIn() {
	const { error } = await db.auth.signInWithOAuth({ provider: 'github', options: { redirectTo: window.location.origin + '/my/' } });
	fail(error);
}

let running = null;
/** Makes the browser's list and the account's list the same. One at a time. */
export const sync = () => (running = (running ?? Promise.resolve()).catch(() => {}).then(syncNow));

async function syncNow() {
	const me = await user();
	if (!me) return void setLastSync(localStorage, null);
	const [{ data, error }, tracked] = await Promise.all([db.from('watches').select('package').order('created_at'), fetch('/search/names.json').then((r) => r.json())]);
	fail(error);
	const last = lastSync(localStorage);
	const base = last?.user === me.id ? last.names : [];
	const next = merge(listed(localStorage), data.map((r) => r.package), base, new Set(tracked));
	remember(localStorage, next.local); // before the waiting below, so an edit made meanwhile is not lost
	if (next.add.length) fail((await db.from('watches').upsert(next.add.map((name) => ({ user_id: me.id, package: name })), { onConflict: 'user_id,package', ignoreDuplicates: true })).error);
	for (let i = 0; i < next.remove.length; i += 100) fail((await db.from('watches').delete().in('package', next.remove.slice(i, i + 100))).error); // in parts, to keep the address short
	setLastSync(localStorage, { user: me.id, names: next.names });
}

function forgetHere() {
	remember(localStorage, []);
	setLastSync(localStorage, null);
}

/** The list stays in the account and leaves this browser, which may be shared. */
export async function signOut() {
	await sync();
	fail((await db.auth.signOut({ scope: 'local' })).error);
	forgetHere();
}

/** For when the list cannot be saved: it stays in this browser, so nothing is lost. */
export async function signOutAnyway() {
	fail((await db.auth.signOut({ scope: 'local' })).error);
	setLastSync(localStorage, null);
}

export async function deleteAccount() {
	fail((await db.rpc('delete_my_account')).error);
	await db.auth.signOut({ scope: 'local' }); // the account is gone, so an error here changes nothing
	setLastSync(localStorage, null); // the list in this browser stays: it is theirs
}
