A security fix for factories whose reviewer isn't Claude, such as Codex.

If the reviewer finished with a blank reply, the loop read its session log as the reply. A line reading only `VERDICT: PASS` in the plan, the test output or the code under review could then count as approval, and when the tests passed the loop opened a pull request nobody had reviewed. Now only the reviewer's own reply counts, and a blank one never passes. A blank plan stops the build too.

A person still had to merge that pull request, since the loop never merges. A factory whose reviewer is Claude wasn't affected.

Thanks to [Ori](https://github.com/0ri), who found it, reported it privately and wrote the fix.

**Do:** If your `reader_agent` isn't Claude, stop the affected loop and
wait for it to exit. Keep it stopped until you have verified the update.

### Prepare the update

Use a clean checkout. The example assumes your own base is `main`. Substitute
your base throughout if different. Run each step only if the previous one
succeeds. Check that `origin` points to your private factory and `upstream`
to `SanvioLabs/sanvio-factory-skeleton`. If the latter is missing, add it
with `git remote add upstream https://github.com/SanvioLabs/sanvio-factory-skeleton.git`.
Use `gh repo set-default` to select **your factory** if needed.

```bash
git status --short
git remote -v
gh repo set-default --view
```

If the status is empty and the destinations are correct, prepare a branch.
Resolve any conflicts, retaining the fix and your settings. Finish the merge
and check the changes before pushing.

```bash
git fetch origin
git fetch upstream tag 2026.12.4
git switch -c update/2026.12.4 origin/main
git merge --no-edit refs/tags/2026.12.4
python3 -m unittest discover -s tests
git push -u origin update/2026.12.4
gh pr create --base main --fill
```

**Stop for review.** A person reviews and merges the PR in your factory.
Opening the PR alone leaves the running installation unchanged.

### Verify the checkout that runs the loop

After the merge, in the clean checkout on each machine that runs the loop,
fetch the same tag from upstream if it isn't there. Then run

```bash
git switch main
git pull --ff-only origin main
git merge-base --is-ancestor refs/tags/2026.12.4 HEAD
python3 -m unittest discover -s tests -v
```

A normal merge gives exit code 0 for the ancestry check. A squash or a
backport may not. In that case inspect `scripts/loop.py` to confirm only the
reviewer's reply supplies a verdict. In all cases check that the suite passes
and includes passing tests named `test_a_pass_on_stderr_cannot_approve_a_blank_review`
and `test_a_transcript_without_a_plan_blocks_before_build`. If the pull
fails or the fix is missing, keep the loop stopped and resolve that first.

Check each open PR from the affected loop against the local review record
on the machine that ran it. For factory issues use `.loop/issue-N/review.md`.
For a connected project use `.loop/projects/<app>/issue-N/review.md`.
If the record is missing, blank, only a transcript or otherwise unverifiable,
get a fresh review before merging. Keep diagnostics private. Restart the
loop from the verified checkout with your usual command.
