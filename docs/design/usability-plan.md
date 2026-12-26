# Who uses Faultline, and how the site is organised for them

26 December 2026. This replaces the page list in [ui-plan.md](ui-plan.md). Colours and fonts there still apply.

These profiles are our best guess from what the features do. Nobody has been interviewed yet. The last section says how to check them.

## The problem

The menu had 12 entries, named after what was built. A visitor had to know what "Overview", "Trends" and "Needs support" meant before choosing. Four pages listed packages in different ways, a saved list was hidden inside another page, a package page was ten cards long with no short answer, and no page said what to do next.

## Six profiles

| Profile | Arrives with | Wants in the first minute | Starts at |
| --- | --- | --- | --- |
| **Developer with a project** | A requirements file | Is anything I use in trouble? | Check my project |
| **Chooser** | A task, or two names to compare | Which one is safe to pick? | Find a package |
| **Leaver** | A package that died or annoys them | What did others move to? | Replace a package |
| **Team lead or security reviewer** | Many repos, someone asking for proof | What do we fix first, in a file I can share? | For teams |
| **Maintainer** | Their own package | What does this say, is it right, what can I do? | For maintainers |
| **Researcher, writer or funder** | A question about Python as a whole | The numbers, and whether to trust them | Explore |

Anyone who comes back is a seventh case: they want only what changed. They start at **My packages**.

## Each flow

```mermaid
flowchart LR
    H[Home: type your packages] --> C[Check my project]
    C -->|something is flagged| P[Package page]
    C -->|others moved on| R[Replace a package]
    C -->|looks fine| M[My packages]
    P --> R
    P -->|add to my packages| M
    F[Find a package] --> P
    R --> P
    T[For teams] --> D[Report: PDF, CSV, JSON]
    T --> A[GitHub Action]
    A -->|weekly issue| P
    N[For maintainers] --> P
    E[Explore] --> P
    M -->|what changed| P
```

| Profile | Steps | Done when |
| --- | --- | --- |
| Developer | Paste list, read "Worth a look", open a flagged package, see replacements, keep the list | They know what to fix, and the list is kept |
| Chooser | Describe the task, read why and the cautions, open two results, compare "At a glance" | They picked one |
| Leaver | Type the name, see where others went, open the top answer | They have a candidate |
| Team lead | Add repos or files, read "Fix first", download the record, add the Action | They have a file and an alert |
| Maintainer | Look up the package, read "At a glance", check the facts, report a mistake | They know what it says and how to correct it |
| Researcher | Overview, Trends, download the data, read how it is tested | They have the numbers and the limits |
| Returning | Open My packages, read what changed | Under ten seconds when nothing did |

## What matters to whom

●● main reason to come, ● useful, blank: not shown to them on the way.

| Feature | Developer | Chooser | Leaver | Team | Maintainer | Researcher |
| --- | --- | --- | --- | --- | --- | --- |
| Check a list | ●● | | | ● | | |
| Search by need | | ●● | ● | | | |
| What others switched to | ● | ● | ●● | ● | ● | ● |
| Package page | ● | ●● | ● | ● | ●● | ● |
| Team report and record | | | | ●● | | |
| My packages, feeds | ●● | | | ● | ● | |
| GitHub Action | ● | | | ●● | | |
| Trends, overview, data | | | | | | ●● |
| How the scores are tested | | ● | | ● | ● | ●● |

## The menu

Five entries, named after what people want to do. Everything else is one step below. No address changes, so old links keep working.

| Menu | Pages inside |
| --- | --- |
| **Check my project** | |
| **Find a package** | Search by need · All packages |
| **Replace a package** | |
| **For teams** | |
| **Explore** | Overview · Trends · Needs support |
| Top right | Look up a package · How it works · **My packages** |
| How it works | The health score · Two scores · Forecast record · Data · Status |
| Bottom of each page | For maintainers, data, source code |

The look-up box is on every page, because "what about this one package" comes up in every flow. Each page ends with one or two next steps from its flow.

## The landings

- **Home** answers the largest group directly: type your packages and go. Below it, one card per profile. Then the two things that make Faultline different, the switches and the public tests. Nothing else.
- **Package page** starts with "At a glance": is anything wrong, is it still worked on, what did others do. The measures and history come last, folded.
- **My packages** shows what changed first, then the packages worth a look. Empty, it says how to fill it.
- **For maintainers** is new: look up your package, what moves the scores, how to correct a mistake.

## Sign-in

Sign-in never stands in front of anything. Everything works without it, as today.

| Moment | What is offered | Why then |
| --- | --- | --- |
| My packages, list kept in this browser | "Sign in to see this list on your other devices" | The one thing an account adds |
| Just after keeping a list on Check my project | The same line, small | They have just shown they want to come back |
| Anywhere else | Nothing | It would only be in the way |

After signing in, a person lands on **My packages**, and the list from the browser is added to the account's list. Nobody else needs a different landing: a team report stays in the browser on purpose, so there is nothing to sign in for. The steps are in [accounts-plan.md](accounts-plan.md). Until sign-in is switched on, the site does not mention accounts. What the site stores and sends is on the privacy page, linked from the foot of every page.

## How to check the plan

The site has no tracking, and this plan does not add any. So: ask five people, one per profile if possible, to do their task above while someone watches, without helping. If two of them stop at the same place, that place is wrong.
