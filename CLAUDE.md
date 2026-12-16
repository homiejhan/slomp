# Working on Slomp

- **Tests:** `cd backend && python -m pytest -q`. All must pass before a change is merged.
- **Merging:** work on a branch, never on main. Once a change passes the tests, open its pull request and merge it
  (rebase) without asking the owner first, then tell the owner what was merged. The owner asked for this on
  Dec 16, 2026.
- **Publishing:** don't start the publish workflow by hand. The scheduled build (`.github/workflows/pages.yml`, every
  six hours) publishes what is on main. After a merge, read the next scheduled build's log and fix what it shows.
- **Records:** what a change found and fixed goes in `docs/VERIFICATION.md`, and the design docs' numbers stay current.
- **Sources:** respect robots.txt on every request, never get past a bot check or a login, and leave out a site whose
  robots.txt turns away AI assistants.
