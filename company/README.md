# Company

Who the agent works for. Everything here is yours, and by default none of it
gets committed: [`.gitignore`](../.gitignore) keeps every file in this folder out of git except
this one.

| File | Holds |
|---|---|
| `COMPANY.md` | What you sell, who for, how you sound, what you won't do |
| `DATA.md` | Where your company's data lives and how the agent reaches it. Where, never what |

Every session reads both before company work. [`AGENTS.md`](../AGENTS.md) says so.

**Why it's ignored.** A copy of a public repo on GitHub is usually public too.
Your company record stays on your machine until you choose otherwise.

**Sharing it with your team.** Once your copy is private, and only then, delete
the `company/*` lines from [`.gitignore`](../.gitignore) and commit the record. Check first:

```bash
gh repo view --json visibility -q .visibility    # should print PRIVATE
```
