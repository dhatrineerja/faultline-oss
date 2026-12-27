// The Supabase project behind sign-in. Both values are public by design: every visitor's browser
// gets them, and the database rules (accounts/schema.sql) decide what they can reach.
// While they are empty, the site does not mention accounts at all.
// Never put a secret key (sb_secret_...) here. account.test.mjs refuses one.
export const url = 'https://bcwcpsxzgntsaoxlqaww.supabase.co';
export const key = 'sb_publishable_2jr50xJUe_fp2zmXy4zsGQ_CIB2CAiI'; // the "publishable" key: sb_publishable_...
export const region = 'the Asia Pacific region'; // where the data is stored, in words, for the privacy page

export const on = Boolean(url && key);
