# Start here

Sanvio Factory is a set of rules, checks and agents you run in your own
accounts. You hand work in, agents draft it and check it, and a person approves
what comes out. Pick the route that sounds like you.

- **I write code, or my team does.** You'll have an agent turn one small issue
  in your repo into a pull request. [Set up a factory](#set-up-a-factory).
- **I run a business and don't write code.** You'll describe one piece of work,
  such as writing proposals, and see whether it can be handed over.
  [Fix one piece of work](#fix-one-piece-of-work).

## Set up a factory

**What it is.** The factory is a GitHub repo of your own that holds the rules and
the loop. Your code stays in its own repo. You label an issue, and the loop plans
it, builds it, runs your tests, has a second agent review the change and opens a
pull request. It never merges. You do.

**What you need**

| You need | Why |
|---|---|
| A computer with `git` and Python 3.9 or newer | The factory is Python scripts, with no packages to install |
| A GitHub account and the [GitHub CLI](https://cli.github.com), signed in with `gh auth login` | The loop reads issues and opens pull requests |
| Claude Code or Codex, signed in | They do the work |
| One low-risk repo on GitHub, with tests | Your first issue goes there |

**What it costs.** Sanvio Factory is free to use. The agents run on your own
account: Claude Code needs a paid Claude plan or a Console account, and Codex
comes with ChatGPT plans. Each issue starts at least three agent sessions, and up
to eleven if the work keeps failing its checks. There's no spending limit until
you set one, and the guide sets it before the first run. Codex doesn't report what
it spends, so the limit can't stop it. On a private repo,
GitHub enforces required checks only on a paid GitHub plan.

**What it can reach.** The loop runs your tests, on code an agent just wrote, as
you, with your files and sign-ins. Start with a repo you trust and an issue you
wrote. The guide says how to contain it before you leave it running.

**Have your agent do it.** Open Claude Code or Codex in any folder and paste this:

```text
Set up Sanvio Factory for me. Download https://raw.githubusercontent.com/SanvioLabs/sanvio-factory-skeleton/main/INSTALL.md with curl, read the whole file, then follow it. Ask me before you create anything, push anything or spend money.
```

For an **unreleased preview** in a new disposable factory, explicitly ask
for the staging preview and replace the guide URL in the prompt with
`https://raw.githubusercontent.com/SanvioLabs/sanvio-factory-skeleton/staging/INSTALL.md`.
The agent must use staging for both the clone and the projects extension.

It asks you six questions, checks your tools, and stops for your yes before it
creates anything. You'll merge one pull request yourself along the way, the one
that lets the factory work on your code.

**Or do it by hand.** [`INSTALL.md`](../INSTALL.md) is the same guide. The steps work by hand too.

**You're done when** one issue in your repo has a pull request you'd be willing to
review. Then read [how the loop works](../README.md#the-loop), and where to run it
before you leave it running.

**Two repos have similar names.** `sanvio-factory-skeleton` is the one this guide
sets up. `sanvio-factory` is an earlier, fuller version with everything built in.

## Fix one piece of work

Think of one job your team does the same way every week: a proposal, a quote, a
report, an order typed from an email into a spreadsheet. Answer these about the
last time someone really did it. Nothing to install.

1. What came in, and from where?
2. What went out, and to whom?
3. What did you check it against? A price list, a template, a rule in someone's head?
4. Who has to approve it before it goes?
5. What went wrong last time, or nearly did?
6. What must never happen? A blank price, a wrong name, something sent without a person reading it?

If you can answer most of them, the work can probably be handed over, with a
person still approving the result. If question 3 is "it depends who does it",
write the rules down first. That helps whoever does the work.

### With us

Send your answers through [sanviolabs.com/contact](https://sanviolabs.com/contact/). Leave out customer
names and anything confidential. The first two weeks of discovery are free, and
end in a written recommendation: stop, use something you already have, connect your
systems, or build. A build has a fixed price, which you see before any work
starts. If we build it, you approve drafts, and you never have to open
GitHub. [How a workflow gets built](https://sanviolabs.com/workflows/) has the questions people ask first.

### On your own

You need the [Claude desktop app](https://claude.com/download) with a paid plan, on a Mac or
Windows computer. You don't need a GitHub account, and you won't type commands.

Open the app's **Code** tab, choose your home folder, and paste this:

```text
Get Sanvio Factory onto this computer for me, without GitHub. I don't write code. Download https://raw.githubusercontent.com/SanvioLabs/sanvio-factory-skeleton/main/INSTALL.md with curl, read all of it, and follow "Without GitHub" if present. If it is missing, stop and tell me. Do not switch versions on your own.
```

If that section isn't available in the release, you can wait or choose a
preview in a new folder. For the preview, explicitly ask for staging,
use `https://raw.githubusercontent.com/SanvioLabs/sanvio-factory-skeleton/staging/INSTALL.md`
in the prompt and ask for the matching `staging.zip`.

When it's done, open the folder it made in the Code tab and say **get me started**.
It asks about 25 short questions, starting with the six above, writes your rules down as you say them, and makes
a check from them. Then it drafts your first real one, for you to read and send
yourself. Everything stays in a folder on your computer, apart from what the AI
model reads to do the work.

**Which plan you have matters.** Use real customers' names and orders only on a
business plan, whose terms rule out training on what you share. On a personal plan,
try it with made-up examples. Either way, leave out health details, allergies
included, unless you have written permission. The guide asks about this before you
paste anything.

It's for one person doing one kind of work, a few times a week. For something that
starts by itself or that a whole team uses, [talk to us](https://sanviolabs.com/contact/).
