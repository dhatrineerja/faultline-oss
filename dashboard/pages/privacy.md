---
title: Privacy
hide_title: true
---

<script>
	import { on as accounts, region } from '../../components/account-config.js';
</script>

# Privacy

No adverts, no tracking, no cookies. {#if accounts}You can use everything without an account.{:else}There are no accounts.{/if}

## What stays with you

**Your files.** A requirements file you paste or drop in is read by the page in your browser. The file is not uploaded.

**Your package list.** If you ask the site to remember it, it is kept in this browser. "Forget my list" removes it.

{#if accounts}

## If you sign in

Signing in is optional. It makes your package list follow you to your other devices, and does nothing else.

| Kept | Why |
| --- | --- |
| What GitHub gives when you sign in: account number, username, name, picture and email address | To know it is you |
| The names of the packages on your list that Faultline tracks, and when each was added | To show the list on your other devices |

We get no password and no access to your code. Nobody else who uses the site can see your list. We send no emails.

It is kept by [Supabase](https://supabase.com/privacy), our sign-in and database provider, in {region}. It is kept until you delete it: "Delete my account" on [My packages](/my/) removes your sign-in details and your list at once. Supabase may hold short-lived logs and backups for a while after that.

GitHub also remembers that you allowed Faultline. You can take that back in GitHub under Settings, Applications.

{/if}

## What leaves your browser

| When | Who hears from your browser | What they get |
| --- | --- | --- |
| You open any page | Vercel, which hosts the site | The page address and your internet address, as with any website |
| You build a report in For teams from repository names | GitHub | The names of the repositories to read |
| You press "Check my versions" in a team report | OSV, a public database of security problems | Package names and versions |
| You turn on smarter search | Hugging Face and jsDelivr | A request for the search model. What you type is not sent |

A link you share from Check my project holds your package names after the # sign. Browsers do not send that part to the site, but anyone with the link can read it.

## About package maintainers

Scores are about packages. The site does not publish or rank the people behind them. The activity data underneath contains public GitHub usernames and is kept private.

## Questions

Open an issue on [GitHub](https://github.com/dhatrineerja/faultline-oss/issues). Issues are public, so leave out anything private.
