# Accounts: the plan

**Built on 26 December 2026, switched on the day after.** Sign-in and a package list that follows the person, without emails. The public values of the Supabase project are in [account-config.js](../../dashboard/components/account-config.js). Emptying them switches sign-in off, and the site then does not mention accounts.

Sending email needs a domain we own, and the owner decided not to buy one, so emails are out. Alerts already work without an account: a list remembered in the browser, one feed per package, and the GitHub Action, whose issue GitHub sends by email.

Where sign-in is offered is in [usability-plan.md](usability-plan.md): on My packages, never in front of anything.

## What a person can do

1. Sign in with GitHub. There is no password to store.
2. See the same list on every device. The browser's list and the account's list are merged; removing a package on one device removes it on the others.
3. Sign out, which clears the list from that browser, because it may be shared.
4. Delete the account and everything in it with one button.

If the database cannot be reached, the list in the browser keeps working and is sent the next time.

## What is stored

| Data | Why |
| --- | --- |
| What GitHub gives at sign-in: account number, username, name, picture, email address | To know who is signed in. Supabase keeps this |
| Names of watched packages that Faultline tracks, and when each was added | To show the list on other devices |

Nothing else: no files, no versions, no company names, no tracking. Names that Faultline does not track could be private packages, so they stay in the browser. Row-level security lets a signed-in person read and change only their own rows ([schema.sql](../../accounts/schema.sql), tested by [schema.check.mjs](../../accounts/schema.check.mjs)). What visitors are told is on the [privacy page](../../dashboard/pages/privacy.md).

Saved company reports are left out on purpose. Today no dependency file leaves the browser, and storing them would end that.

## How it works

```mermaid
flowchart LR
    U[My packages, in the browser] -->|sign in| G[GitHub] --> S[Supabase sign-in]
    U <-->|own rows only| D[(Supabase: watched packages)]
    R[Data refresh on GitHub Actions] -->|asks for the date| D
```

The site stays static. A free Supabase project is paused after about a week without use, so the refresh job asks it for the date ([keep_awake.mjs](../../ops/keep_awake.mjs)).

## Switching it on

1. **Supabase:** create a free project. Open the SQL Editor, paste all of `accounts/schema.sql`, press Run.
2. **Supabase:** Authentication, Sign In / Providers, GitHub. Copy the callback URL shown there and leave the page open.
3. **GitHub:** Settings, Developer settings, OAuth Apps, New OAuth App. Name `Faultline`, homepage `https://faultline-umber.vercel.app`, redirect URI (the callback): the URL from step 2. Leave "Enable Device Flow" off. Register, then generate a client secret.
4. **Supabase:** paste the client ID and secret into the GitHub provider, enable it, save. The secret goes nowhere else. Switch the Email provider off: only GitHub is used.
5. **Supabase:** Authentication, URL Configuration. Site URL `https://faultline-umber.vercel.app`, redirect URL `https://faultline-umber.vercel.app/my/`.
6. **Code:** put the project URL, the publishable key and the region into `account-config.js`. All three are public. Never the secret key.
7. Sign in on two devices, change the list on one, check the other, then delete the account.
