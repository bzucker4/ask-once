# Ask Once

**Stop asking every reporter which version they're on.**

On most projects, a maintainer's first reply to a bug report asks for something the report left out: the version, the full error, a minimal repro. Each one costs a round trip, and some reporters never come back. Ask Once is a Claude Code plugin that finds what you keep asking for, shows how much delay each question caused, and adds it to your issue form so reporters answer it upfront.

Here's what a report looks like (made-up data):

````text
# Ask once: acme/widget

**A maintainer's first reply asked for more on 5 of 6 issues. 2 kinds of question cover 5 of them.**

| Times asked | Question | Reporter's median wait to answer | Never answered | In the form now |
|---|---|---|---|---|
| 3 | Which version are you on? | 16 hours | 1 | missing |
| 2 | Can you paste the full error? | 3.0 days | 1 | optional |

## 1. Which version are you on?

Add to the form: an **input** field labeled "Version".

- [#1](https://github.com/acme/widget/issues/1): "Which version of widget are you on?" (30 hours)
- [#2](https://github.com/acme/widget/issues/2): "Which version of widget are you on?" (3 hours)
- [#3](https://github.com/acme/widget/issues/3): "Which version of widget are you on?" (never answered)

## 2. Can you paste the full error?

Add to the form: a **textarea** field labeled "Full error output". It is already there, so make it required or clearer.

- [#4](https://github.com/acme/widget/issues/4): "Can you paste the full error output?" (3.0 days)
- [#5](https://github.com/acme/widget/issues/5): "Can you paste the full error output?" (never answered)

Read 6 issues from the last 12 months, downloaded 2026-12-31.
````

## Install

In Claude Code:

```
/plugin marketplace add bzucker4/ask-once
/plugin install ask-once@atlas-creative-ask-once
```

Needs Python 3.9 or later and the [GitHub CLI](https://cli.github.com), signed in. Checking forms also needs PyYAML (`pip install pyyaml`).

## Use

```
/ask-once:ask-once owner/repo
```

Or just ask: "what do I keep asking for in my issue replies?" It reads the last 12 months by default.

## How it works

1. It reads each issue's first reply from someone with maintainer access, and keeps the ones that ask the reporter for something.
2. Claude groups those requests by what was asked for and checks them against your current issue form.
3. A script checks the grouping: every issue must exist, every quote must be a maintainer's exact words, and every group needs at least two issues. Then it measures how long reporters took to answer.
4. Claude updates your issue form, and the script checks the form against GitHub's rules before you commit.

Run it again a few months later. If a question still keeps coming up, the field is in the wrong place or worded badly.

## What it touches

- Reads issues through your own GitHub CLI. It never posts, closes, labels or comments.
- Edits files in `.github/ISSUE_TEMPLATE/` only after you choose what to change.
- Keeps the download in one temporary file and leaves usernames out of the report.
- No telemetry. See [PRIVACY.md](PRIVACY.md).

GitHub issues only for now, not Discussions, GitLab or Jira.

## Develop

```bash
git clone https://github.com/bzucker4/ask-once.git
cd ask-once
pip install pytest pyyaml
pytest
```

## Support the work

Ask Once is free and MIT licensed. If it saves you a few hundred "which version?" replies, you can [sponsor on GitHub](https://github.com/sponsors/bzucker4) or [buy me a coffee](https://buymeacoffee.com/atlascreative). A star helps other maintainers find it.

Also by Atlas Creative:

- [Asked Twice](https://github.com/bzucker4/asked-twice): find the questions people keep opening issues about
- [Cold Clone](https://github.com/bzucker4/cold-clone): find out if your README works for a stranger
- [Spare Key](https://github.com/bzucker4/spare-key): write down how your project gets released, so you're not the only one who can
- [Starter kits and templates](https://atlascreative0.gumroad.com)
