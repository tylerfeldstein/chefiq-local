# Versions and releases

## Release or only a push

A release is for a change that people get through the update in Home Assistant, so for a change in `custom_components/chefiq_local`. Guides, tests and
tools are a push to `main` without a new version.

## Which number goes up

| Number | It goes up when |
|---|---|
| The last: 1.0.6 → **1.0.7** | What is there gets better: a fix, a nicer look, one more setting or food |
| The middle: 1.0.7 → **1.1.0** | It can do something big that it couldn't do before |
| The first: 1.1.0 → **2.0.0** | People have to change something themselves, or something stops working for them |

If you hesitate, take the smaller step. The version goes up once for each release. A published version is never used again.

## The notes

**No release without notes that follow this standard.** `dev/release.sh` checks them and refuses otherwise. People read them in the update window
of Home Assistant, before they decide, and most of them have never seen the code.

The notes are in `docs/releases/<version>.md`, in this order:

| Part | What it says | Needed |
|---|---|---|
| The first lines, without a heading | What was wrong or missing, and for whom it matters. One to three sentences | Always |
| `## What changes for you` | Everything that people see, hear or have to do differently, each as a point with what it was before. Name keys and pages as they are on the screen | Always |
| `## Why it was wrong` | The cause, in words that need no code | For a fix |
| `## Before and after` | Measured numbers in a table, and what they come from. °F and °C | When something is more exact, faster or smaller |
| `## Good to know` | What is still not good, what looks different on purpose, and who won't notice anything | Always |
| `## What you have to do` | Each step, or "Nothing" and what stays as it is | Always |
| `## Update, or go back` | The steps for both, with the version to go back to | Always |

- Keep every paragraph and every point on one line, because GitHub breaks the lines of a release where the file does.
- Write for somebody who cooks. No file names, functions or commit messages, and no "various improvements".
- A change that got worse for somebody is named as plainly as one that got better.
- Only claim what was measured or seen. Say whether numbers come from simulated or from real cooks.
- A picture helps when the page looks different.
- A small release has short notes, but all of the parts.

## Make a release

1. See what has changed, and choose the number:

   ```bash
   git log --oneline "$(git describe --tags --abbrev=0)"..main -- custom_components
   ```

2. Run the tests in [Contributing](../../CONTRIBUTING.md#change-the-code) that fit the changes.
3. Write `docs/releases/<version>.md`, and compare it with that list: every change that people notice has to be in it.
4. Set `version` in `custom_components/chefiq_local/manifest.json` and commit both with `Version <version>` as the message.
5. Look at what would go out. This checks the notes and the version and publishes nothing:

   ```bash
   dev/release.sh
   ```

6. Publish it. It pushes `main`, makes the release and its tag, and checks that it's the latest one:

   ```bash
   dev/release.sh publish
   ```
