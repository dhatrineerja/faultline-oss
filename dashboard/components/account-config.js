// The Supabase project behind sign-in. Both values are public by design: every visitor's browser
// gets them, and the database rules (accounts/schema.sql) decide what they can reach.
// While they are empty, the site does not mention accounts at all.
// Never put a secret key (sb_secret_...) here. account.test.mjs refuses one.
export const url = '';
export const key = ''; // the "publishable" key: sb_publishable_...
export const region = ''; // where the data is stored, in words, for the privacy page

export const on = Boolean(url && key);
