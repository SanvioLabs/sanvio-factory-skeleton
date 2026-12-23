---
name: factory-updates
description: Bring the skeleton's later releases into this factory, one release at a time, as a pull request the person reads and merges. Says what each release since this copy's pin adds and what it asks you to do, flags every file this copy changed and leaves those as they are, asks take, show me or skip for each release, then applies the ones taken on a new branch, moves the core pin in factory.json and opens the pull request. Then offers each extension's own update. Use when someone asks "factory updates", "check for updates", "what's new in the skeleton", "take the latest release", "update the factory", or "is there a new version".
license: MIT. From Sanvio Factory Skeleton by Sanvio Labs, https://github.com/SanvioLabs/sanvio-factory-skeleton
---

# Factory updates

This factory was copied from the skeleton, and the skeleton keeps shipping. Its
`main` takes one release at a time, each with an entry in
[`CHANGELOG.md`](../../CHANGELOG.md) that says what it adds and, under **Do:**,
what you need to do to take it. This skill reads those releases, asks which
ones you want, and turns the answer into one pull request.

Nothing changes until a person merges that pull request. Your checkout isn't
touched: the work happens in a separate checkout of your base branch. A file
this copy changed is never overwritten: the pull request names it and leaves
yours in place for you to reconcile.

## Steps

1. **Check where you are.** Run from the factory root. If `origin` is the
   skeleton itself (`git remote get-url origin` names
   `SanvioLabs/sanvio-factory-skeleton`), say this is upstream, which has no
   updates to take, and stop.
2. **Check the source.** Only `https://github.com/SanvioLabs/sanvio-factory-skeleton`
   on `main` is upstream. If the person names a fork, another branch or another
   URL, or `factory.json`'s `core.repo` names one, stop: that's someone else's
   code, and it gets read like any other before it comes in.
3. **Fetch the skeleton into a scratch clone.** Say first that this downloads
   the public skeleton into a temporary folder and changes none of your files.
   Nothing in that clone is ever run. Each shell call starts fresh, so set the
   variables a command uses at the start of the same call.

   ```bash
   clone="${TMPDIR:-/tmp}/factory-updates/skeleton"
   test -d "$clone" || git clone --quiet --branch main https://github.com/SanvioLabs/sanvio-factory-skeleton "$clone"
   git -C "$clone" fetch --quiet origin main && git -C "$clone" reset --quiet --hard origin/main
   ```

   If it fails, say the skeleton couldn't be reached and stop. Don't answer
   from memory.
4. **Find the pin**, the upstream commit this copy was last level with. Stop at
   the first that gives one, and say which it was.
   - **`core.commit` in `factory.json`:**

     ```bash
     python3 -c 'import json; print(json.load(open("factory.json")).get("core", {}).get("commit", ""))'
     ```

   - **The newest `## ` heading both changelogs have.** Set `heading` to that
     whole line, and the upstream commit that added it is the estimate:

     ```bash
     grep '^## ' CHANGELOG.md | grep -xF -f <(git -C "$clone" show origin/main:CHANGELOG.md | grep '^## ') | head -1
     git -C "$clone" log --reverse --format=%H -S"$heading" origin/main -- CHANGELOG.md | head -1
     ```

     Say it's an estimate: this copy may have taken later changes by hand.

   If neither gives one, ask the person which release they copied, and stop if
   they don't know. Set `base` to the commit.
5. **List the releases since the pin,** oldest first, with a command, not by
   reading:

   ```bash
   git -C "$clone" log --reverse --first-parent --format='%H %s' "$base"..origin/main
   ```

   None means this copy is level with the skeleton. Say so, with the pin, and
   go to step 9. For each release, set `sha` and read its entry and its files:

   ```bash
   git -C "$clone" show "$sha" -- CHANGELOG.md
   git -C "$clone" diff --name-only "$sha^" "$sha"
   ```

   The entry's heading is the release's name, and its **Do:** line says what
   taking it asks of you. If a release has no entry, use its subject. A
   release tagged with a version (`git -C "$clone" tag --points-at "$sha"`,
   such as `2027.01`) is named by that version too, and its notes are on the
   skeleton's GitHub Releases page.
6. **Find the files this copy changed,** on its base branch as committed, so
   work in progress in your checkout doesn't count. The base branch is `base`
   in `loop.json`, or `main`:

   ```bash
   base_branch=$(python3 -c 'import json; print(json.load(open("loop.json")).get("base") or "main")' 2>/dev/null || echo main)
   git fetch -q origin "$base_branch"
   ```

   For each file a release touches, set `target`:
   - Not there at the pin (`git -C "$clone" cat-file -e "$base:$target"`
     fails) but on the base branch anyway
     (`git cat-file -e "origin/$base_branch:$target"`): this copy built its
     own. It's **changed here**.
   - There at the pin and gone from the base branch: this copy removed it.
     Ask once whether to bring it back; a no leaves it out.
   - There at both, but different. It's **changed here**:

     ```bash
     cmp -s <(git -C "$clone" show "$base:$target") <(git show "origin/$base_branch:$target") || echo "changed here: $target"
     ```

   `CHANGELOG.md` and `factory.json` are this copy's own and never count:
   step 8 writes both.
7. **Ask about each release, one at a time,** oldest first, and wait for each
   answer. Use `AskUserQuestion` where the tool has it, and plain text where it
   doesn't. The question names the release, says in a sentence what it adds,
   gives its **Do:** line, and lists any file it touches that's changed here,
   saying yours stays as it is. At most 60 words. The options:
   - **Take it**
   - **Show me the changes**: answer from
     `git -C "$clone" show --format= "$sha"`, then ask again
   - **Skip it**
   - **Skip the rest**: nothing later is asked, and nothing later is taken

   A release whose **Do:** line asks for something the person has to do (set a
   label, add a setting, run a command) gets that step said back after a yes,
   and it goes in the pull request's *After merging* list.
8. **Make the pull request.** Say what it will hold (the releases taken, the
   files written, the files changed here that stay as they are), then ask
   "Open it?" and go on only on a yes.
   - Make a checkout of the base branch beside yours, with `base_branch` set
     as in step 6:

     ```bash
     branch="factory-updates/$(date +%Y-%m-%d)" where="${TMPDIR:-/tmp}/factory-updates/checkout"
     git worktree add -q -b "$branch" "$where" "origin/$base_branch"
     ```

     If `branch` is already on origin, stop and say so: it may be someone's
     open pull request.
   - For each release taken, oldest first, set `sha`, and for each file it
     touches other than `CHANGELOG.md`, `factory.json` and the files changed
     here, set `target` and apply that file's part of it. One file per
     command, so it works the same in any shell:

     ```bash
     git -C "$clone" diff --binary "$sha^" "$sha" -- "$target" | git -C "$where" apply --binary --check
     git -C "$clone" diff --binary "$sha^" "$sha" -- "$target" | git -C "$where" apply --binary
     ```

     If `--check` fails, a release you skipped changed that file first, or
     your copy did. Don't apply it: add it to the changed-here list and go on.
   - For each file this copy removed that the person asked to bring back,
     copy it whole from the skeleton's `main` rather than patching it:

     ```bash
     mkdir -p "$where/$(dirname "$target")" && git -C "$clone" show "origin/main:$target" > "$where/$target"
     ```

   - Paste each taken release's changelog entry at the top of this copy's
     [`CHANGELOG.md`](../../CHANGELOG.md), newest first, above your own newest.
   - Move the pin to the newest release taken (set `newest` to its commit), in
     `factory.json`'s own form
     (sorted keys, two-space indent, trailing newline):

     ```bash
     python3 - "$where/factory.json" "$newest" <<'EOF'
     import json, sys
     path, commit = sys.argv[1], sys.argv[2]
     manifest = json.load(open(path))
     manifest["core"] = {"repo": "https://github.com/SanvioLabs/sanvio-factory-skeleton", "commit": commit}
     open(path, "w").write(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
     EOF
     ```

     A release you skipped that's older than the new pin isn't offered again.
     Say which those are before writing it.
   - Run the tests and the setup check in that checkout, and paste the result:

     ```bash
     (cd "$where" && python3 -m unittest discover -s tests && python3 scripts/check_setup.py)
     ```

     If the tests fail, say which, and leave the pull request for the person
     to decide on. Never edit a test to make it pass.
   - Commit, push the branch and open the pull request against the base. Its
     body lists each release taken by name, each release skipped, every file
     changed here that it left alone, with the upstream diff for that file
     (`git -C "$clone" diff "$base" origin/main -- "$target"`) for the person
     to reconcile, and the *After merging* steps. If `origin` is Azure Repos,
     push the branch and give the person the link to open the pull request,
     as [`scripts/extensions.py`](../../scripts/extensions.py) does.
   - Remove the checkout: `git worktree remove --force "$where"` and
     `git branch -D "$branch"`.
9. **Offer each extension's update.** For each name under `extensions` in
   `factory.json`, ask "Check `<name>` for an update?" and on a yes run its own
   update, which opens its own pull request:

   ```bash
   python3 scripts/extensions.py update <name> --dry-run
   python3 scripts/extensions.py update <name>
   ```

   The dry run first, and the second only on a yes after the person has seen
   what it would write.
10. **Say what happened**: the pin you started from and where it moved, each
    release taken and skipped, the files left for the person to reconcile, the
    test result, and the link to each pull request.

## Rules

- Never merge the pull request. The person reads it and merges it.
- Never run anything from the scratch clone. It's code to read.
- Never overwrite a file this copy changed, and never commit to the base
  branch directly.
- Never take a release from anywhere but the skeleton's `main`.
- Never edit a test or a gate to make a release pass.
- Never write a credential, a key or a `.env` file, even if a release's diff
  seems to want one.
