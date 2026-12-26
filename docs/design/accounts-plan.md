# Accounts: the plan

**Next up, decided 26 December 2026: sign-in and a synced watch list, without emails.** Sign-in works on the current address. Only sending email needs a domain we own, and the owner decided not to buy one, so the email steps below stay parked. Alerts already work without an account: a list remembered in the browser, one feed per package, and the GitHub Action, whose issue GitHub sends by email.

Nothing here is live. The full plan does one thing: sign in, choose packages to watch, get an email when something changes. The first version leaves out the email.

Where sign-in is offered, and where people land after it, is in [usability-plan.md](usability-plan.md): on My packages, never in front of anything.

## What a user can do

1. Sign in with GitHub or Google. There is no password to store, and no sign-in email to send.
2. Add packages to a watch list, one by one or by pasting a requirements file. Only the names of packages Faultline tracks are saved.
3. Get at most one email a day, and only if a watched package was archived, marked inactive, got an unfixed security advisory or had one fixed, or released again after a year or more.
4. Turn emails off from any email, and delete the account and everything in it with one button.

Saved company reports are left out on purpose. Today no dependency file leaves the browser, and storing them would end that.

## What is stored

| Data | Why |
| --- | --- |
| Email address and sign-in id | To sign in and to send the email |
| Watched package names | To know what to report |
| Whether emails are on, and the day of the last one | To respect the choice and never send twice |

Nothing else: no files, no versions, no company names, no tracking. Row-level security lets a signed-in person read and change only their own rows ([schema.sql](../../accounts/schema.sql)).

## How it works

```mermaid
flowchart LR
    B[Hourly site build] -->|what changed| C[(changes.csv)]
    U[Watch page in the browser] -->|own rows only| D[(Supabase)]
    C --> J[Daily job on GitHub Actions]
    D --> J
    J -->|one digest per person| M[Email service] --> P[Inbox]
```

The site stays static. The change list already exists (`src/faultline/changes.py`) and also feeds the public feeds, which need no account.

## What it needs

| Piece | Choice | Free plan | Note |
| --- | --- | --- | --- |
| Sign-in and database | Supabase | 50,000 monthly users, 500 MB | A free project is paused after 7 days without activity. The daily job keeps it active |
| Email | Resend | 100 emails a day, 3,000 a month | **Needs a domain we own.** Without one it only sends to our own address |
| Domain | Any registrar | Not free, paid yearly | Emails cannot be sent from the vercel.app address, and Gmail addresses are not accepted as senders |

The free plan caps the service at about 100 people who get an email on the same day. Figures were read on 26 December 2026; check them before launch.

## Order of work

1. Done: find the changes, and the feeds that need no account.
2. Owner: create a free Supabase project and set up GitHub sign-in for it.
3. Sign-in, a watch list that follows the account, delete button, privacy page.
4. Parked until there is a domain. Daily job: test run that sends to nobody, then to the owner only, then open to everyone.

## Before it opens to anyone

- A privacy page that says what is stored, where, for how long and how to delete it.
- A test that one user cannot read or change another user's rows.
- An unsubscribe link that works without signing in.
- The job sends nothing if the change list looks wrong, for example when hundreds of packages change in one day.
