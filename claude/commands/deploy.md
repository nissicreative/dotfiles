Push the current branch, then merge it into the production branch (main or master) and push it.

Steps:
1. Run `git status` to confirm the working tree is clean. If there are uncommitted changes, stop and tell the user.
2. Identify the current branch and the production branch (`main` if it exists, otherwise `master`).
3. Identify the remote: use `github`. If `git remote` has no `github` remote, fall back to `origin`. Use this remote for every push and pull below.
4. Push the current branch to the remote.
5. Checkout the production branch and pull the latest from the remote.
6. Merge the current branch into the production branch using `--no-ff`.
7. If there are merge conflicts, stop and clearly describe what conflicted so the user can resolve them manually.
8. Push the production branch to the remote.
9. Switch back to the original branch.
10. Confirm success with a one-line summary: what was merged and where.

If any push or pull fails, stop at that step and report the error. Don't continue to the merge or the next push.
