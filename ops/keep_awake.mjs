// A free Supabase project is paused after a week without use. This asks it for today's date.
// Does nothing while sign-in is off. Uses only the public key.
import { on, url, key } from '../dashboard/components/account-config.js';

if (on) {
	const answer = await fetch(`${url}/rest/v1/rpc/ping`, { method: 'POST', headers: { apikey: key, 'Content-Type': 'application/json' }, body: '{}' });
	console.log('accounts database:', answer.status, (await answer.text()).slice(0, 100));
	if (!answer.ok) process.exitCode = 1;
} else console.log('sign-in is off');
