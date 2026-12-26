---
title: For maintainers
hide_title: true
---

# You maintain one of these packages?

See what Faultline says about it, check that it is right, and get mistakes fixed. The scores describe a project, never the people behind it.

<LookUp big={true} />

## Something is wrong

[Open an issue](https://github.com/dhatrineerja/faultline-oss/issues/new) with the package name and what is off. The usual ones:

| What you see | Why, and what helps |
| --- | --- |
| Wrong repository, or none | We match it from the links on PyPI. Add a "Source" link to your project's metadata, or tell us |
| "Not active on PyPI", but you are | PyPI says so: an "Inactive" classifier in your metadata, or the project was archived there |
| An advisory you have fixed | We read [OSV](https://osv.dev), and only for your newest release. Check that the advisory lists the fixed version |
| Low score, but the package is finished | A quiet package gets a low score. If it is widely used and has no known problem, it is marked "possibly stable" |
| Work we do not see | We only see GitHub. GitLab, mailing lists and private work do not count |

## What moves the scores

- **Health score:** people who merge or release, contributors who come back, how fast people get a reply, how pull requests are handled, releases, how many people share the work, and the health of what you depend on. [Weights and known biases](/about/)
- **Recency score:** the last commit by a person and the last release. Commits by bots do not count. [How it was tested](/score/)

Releasing only to raise a number helps nobody. If your package is done, saying so in the README helps the people who find it here.

## Stepping back from a package?

A clear signal is kinder to users than silence:

1. Say so at the top of the README, and name a replacement if there is one.
2. Archive the project on PyPI, or add the `Development Status :: 7 - Inactive` classifier in a last release.
3. Archive the repository on GitHub when you are done with it.

Faultline shows each of these on the package page, and people who follow the package are told.

## See who is moving

[What people switched to](/switches/) shows which packages projects moved to and from, including yours if enough of them did.
