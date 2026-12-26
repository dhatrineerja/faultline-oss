// Can one user see or change another's data? Runs schema.sql in a local Postgres; no account needed.
//   npm i --no-save @electric-sql/pglite && node accounts/schema.check.mjs
import { PGlite } from '@electric-sql/pglite';
import { readFileSync } from 'node:fs';

const db = new PGlite();
let bad = 0;
const ok = (name, passed) => {
	console.log(passed ? 'ok  ' : 'FAIL', name);
	if (!passed) bad++;
};
// what Supabase provides before our file runs, including its generous default grants
await db.exec(`create role anon; create role authenticated;
create schema auth; grant usage on schema auth, public to anon, authenticated;
alter default privileges in schema public grant all on tables to anon, authenticated;
create table auth.users (id uuid primary key, email text);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.uid', true), '')::uuid $$;
grant execute on function auth.uid() to anon, authenticated;`);
await db.exec(readFileSync(new URL('./schema.sql', import.meta.url), 'utf8'));

const A = '00000000-0000-0000-0000-00000000000a';
const B = '00000000-0000-0000-0000-00000000000b';
await db.query(`insert into auth.users values ($1,'a@x'),($2,'b@x')`, [A, B]);
const as = async (role, uid, sql) => {
	await db.exec(`reset role; select set_config('request.uid','${uid ?? ''}',false); set role ${role}`);
	try {
		return await db.query(sql);
	} catch (e) {
		return { error: e.message, rows: [] };
	} finally {
		await db.exec('reset role');
	}
};
const user = (uid, sql) => as('authenticated', uid, sql);
const visitor = (sql) => as('anon', null, sql);
const count = async (t) => Number((await db.query(`select count(*) n from ${t}`)).rows[0].n);
const add = (uid, name) => `insert into watches (user_id, package) values ('${uid}','${name}')`;

ok('A can add', !(await user(A, add(A, 'httpx'))).error);
ok('B can add', !(await user(B, add(B, 'numpy'))).error);
ok('A cannot add for B', !!(await user(A, add(B, 'x'))).error);
ok('A sees only their own list', (await user(A, 'select package from watches')).rows.map((r) => r.package).join() === 'httpx');
await user(A, `delete from watches where user_id='${B}'`);
ok("A cannot remove from B's list", (await count('public.watches')) === 2);
ok('A cannot change rows', !!(await user(A, `update watches set package='y'`)).error);
ok('A cannot empty the table', !!(await user(A, 'truncate watches')).error);
ok('A cannot read the accounts', !!(await user(A, 'select * from auth.users')).error);
ok('a visitor cannot read lists', !!(await visitor('select * from watches')).error);
ok('a visitor cannot add', !!(await visitor(add(A, 'z'))).error);
ok('a visitor cannot delete an account', !!(await visitor('select delete_my_account()')).error);
ok('a visitor can ping, which returns only the date', Object.keys((await visitor('select ping()')).rows[0] ?? {}).join() === 'ping');
ok('odd package names are refused', !!(await user(A, add(A, '<script>'))).error);
const many = await user(A, `insert into watches (user_id, package) select '${A}', 'p'||g from generate_series(1,500) g`);
ok('no more than 500 packages', /500/.test(many.error ?? '') && (await count('public.watches')) === 2);
await user(A, 'select delete_my_account()');
ok('deleting removes A completely, and only A', (await count('auth.users')) === 1 && (await count('public.watches')) === 1);
process.exit(bad ? 1 : 0);
