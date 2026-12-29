---
name: orientation
description: Get someone started with this factory, whether or not they write code. Asks which they are. For code, it takes them through setup to their first issue. For any other work, such as proposals, quotes or a weekly report, it takes their rules down in conversation, writes a check, and drafts the first real one, with no GitHub and no terminal. Use when someone runs /orientation, says "get me started", "I'm new", "how do I use this", "help me with proposals", or asks where to begin.
license: MIT. From Sanvio Factory Skeleton by Sanvio Labs, https://github.com/SanvioLabs/sanvio-factory-skeleton
---

# Orientation

Get one useful thing done in the first sitting, then stop.

Ask one question at a time and wait. Use everyday words, and say what a thing is
the first time you name it. Run every command yourself: never ask someone who
doesn't write code to open a terminal or read an error. Say what went wrong in a
sentence, and what you'll do about it.

## 1. Which are they?

Ask: "What would you like to do first?"

1. **Hand over some coding work.** They have a code repo. Go to *Code*.
2. **Hand over a piece of work that isn't code,** such as a proposal, a quote or a
   report. Go to *A piece of work*.
3. **Look around.** Say in five sentences what the factory is, from
   [`README.md`](../../README.md), then ask again.

## Code

Run `./factory check` and show what it prints. If the factory isn't on a repo of
their own yet, or no project is connected, follow [`INSTALL.md`](../../INSTALL.md) from the first
step that isn't done, with its rules about asking first. If all of that is in
place, help them write one small issue and hand over to
[`loop-control`](../loop-control/SKILL.md).

If they don't know which work to hand over, the `discovery` extension runs a
session on that. Offer it.

## A piece of work

Everything goes in `company/work/<name>/`. That folder stays on this computer. If
the factory is on GitHub, git leaves the folder out, so nothing in it is ever
published. Say that it stays here.

### 1. Agree what you may see

Before they paste or open anything real, ask: "Is the AI account you're using a
business one, such as a Team or Enterprise plan or an API account, or a personal
one?" Don't guess it from what you can see.

| Their account | What you may work with |
|---|---|
| Business, with terms that rule out training on their data | Customers' names, contact details and what they ordered |
| Personal, or they aren't sure | Made-up customers and orders only. Help them make one that looks like the real thing. Their own price list and rules are theirs to share |

On any account, leave out health details, which includes allergies, and payment
cards, government IDs, anything about children, and staff records. Those need
written permission first. If the work can't do without one, such as an allergy on
a catering order, the draft leaves it out, and your notes to them say only that
there's something to add by hand, never what it is. If they paste one anyway, say
so, and save what they pasted without it.

Write the answer, and the date, at the top of `rules.md`.

### 2. Hear about the last time

Ask what the business is called, unless `company/COMPANY.md` says. Then ask about
the last time someone really did this, never how it usually goes. Where step 1 says
made-up only, ask them to leave out who it was for:

1. What came in, and from where?
2. What went out, and to whom?
3. What did you check it against: a price list, a template, a rule someone knows?
4. Who says yes before it goes?
5. What went wrong last time, or nearly did?
6. What must never happen?

If they already have the answers written down, read those and ask only what's
missing. Ask for one finished example they were happy with, within what step 1
allows.

### 3. Take the rules down

The rules are usually in someone's head. That's normal, and it isn't a reason to
stop. Say: "Tell me the rules the way you'd tell a new person on their first day.
I'll write them down."

If they say "just ask me", do. Whatever they've said, ask about each of these that
fits the work, one at a time, because people forget to mention them:

- What makes a job cost more than the list says?
- What gets added: delivery, staff, tax, a minimum?
- Is this price list the current one?
- What happens with something that isn't on it?
- Is there a deposit?
- How long is the offer good for?
- What can't you promise until you've checked something else?
- When do you make an exception, and who decides?

Write `rules.md`: numbered, one rule to a line, each one something a stranger could
check by reading the result. Use their words. When a rule is vague ("a fair
discount"), ask for the number or who decides. Never fill a gap with a rule, a
price or a name of your own.

Mark each rule:

- **[check]** a script can decide it: a price matches the list, a total adds up,
  a section is there.
- **[read]** it takes a reader: the tone, whether it answers what was asked.
- **[person]** only they can decide it: a discount, a date they can promise.

Read it back and ask what's missing. If someone else does the work, they should
read it too. Don't go on until they've said it's right.

### 4. Write the check

Write `check.py` in the same folder, standard library only, for the [check]
rules. It takes a draft's folder, prints one line for each rule broken, naming its
number and what it found, or `PASS`.

- It reads prices from their list and does the sums itself. It never trusts a
  total in the draft. Use `decimal` for money, never `float`.
- It looks for each name, amount and date in the copy of the request in `inbox/`,
  anywhere in the text, since the next request won't be laid out like this one. One
  that isn't there is a failure: a wrong customer's name is an easy mistake.
- It takes a [person] answer, such as a discount they've agreed or a distance only
  they know, only when
  `notes.md` records it in a line of its own: what, who said so and the date.
  Write that line only when they've told you.
- It fails on an empty value, `TBD`, `TODO` or a `{{placeholder}}`.
- If it can't read a file, that's a failure and never a `PASS`.

Then prove it: make one good example, and one broken copy for each [check] rule.
The good one passes, and each broken one fails on its own rule. Keep them in
`examples/`. Tell the person what it catches in a sentence each, not the code.

### 5. Do the first one

1. Read the account line at the top of `rules.md`, every time. If it says made-up
   examples only, say so before they paste anything. Then they paste or attach what
   came in, and you save it in `inbox/`, without the details step 1 leaves out.
2. Draft into `out/<date>-<short-name>/`:
   - `customer.txt`, exactly what the customer gets, ready to paste into an email.
     Plain text, no Markdown, no file names, no notes.
   - `notes.md`, for them alone: what you weren't sure of, every [person] rule that
     needs their answer, and anything to add by hand.
3. Run the check. Fix the draft until it prints `PASS`. Never change the check or a
   rule to make a draft pass.
4. Give the draft and `rules.md` to [`agents/reviewer.md`](../../agents/reviewer.md) in a session of its
   own, reading as the person who'll receive it. Fix what it finds and check again.
   When only the owner knows the answer, put the question in the notes instead.
5. Show them `customer.txt` in full, then the notes. Ask what they'd change.

They send it. You never do.

### 6. Keep what they change

When they change something, ask if it's always true. If it is, it becomes a rule, and
a check if a script can decide it. If it was just this once, leave the rules alone. If
they aren't sure, list it at the end of `rules.md` as not settled, and ask next time.

Tell them how to do the next one: open the factory's folder, the one they opened
today and not the one inside it, and say "do the next <name>". On a personal account,
add that the next one is made-up too, until they have a business plan. When you hear
that, read `rules.md` and start at step 5.

End by saying where the files are, what the check catches, what it can't, and that
they still read every one before it goes.

## When to bring in help

Say so plainly, and don't push on, when:

- the work needs the details step 1 leaves out
- it should start by itself, or reach into another system
- several people will do it, or it's done many times a day

The `workflows` extension is built for that, and it needs GitHub and someone
technical. So does asking Sanvio Labs: https://sanviolabs.com/contact.
