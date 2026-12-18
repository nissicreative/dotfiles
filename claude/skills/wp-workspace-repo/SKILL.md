---
name: wp-workspace-repo
description: >
    Turn a local WordPress/Bricks workspace folder (one that edits a remote
    site through its MCP server and holds no site code) into a private GitHub
    repo, so the same project context is available on another machine. Moves
    Claude's auto-memory for the project into docs/notes/ and lists it in
    CLAUDE.md, writes a .gitignore, checks for credentials, then creates and
    pushes a private repo under the nissicreative account. Use when the user
    runs `/wp-workspace-repo`, asks to "push this workspace to GitHub",
    "put this site folder in a repo", "make this available on my laptop",
    or wants to move a project's Claude memory into the repo.
---

# WP workspace repo

A workspace folder holds `CLAUDE.md`, docs, assets, backups and snippets for
a site that lives elsewhere (usually Forge). Claude's auto-memory for it sits
outside the folder, keyed by its absolute path, so it doesn't travel with the
repo. This skill puts everything worth keeping into the folder, then pushes
the folder to a new private repo.

Creating the remote is the only outward-facing step. Do everything else, then
confirm once before Step 6.

## Step 1: Preflight

Run in parallel:

- `git -C <dir> rev-parse --is-inside-work-tree` and, if it's a repo,
  `git remote -v` and `git status --short`
- `gh auth status` (expect the `nissicreative` account, SSH protocol)
- `gh repo view nissicreative/<folder-name>`, which should fail because the
  name isn't taken yet
- A file listing with sizes (`find . -type f -not -path './.git/*'`, `du -sh`)

Stop and report if the folder already has a remote, or if the repo name is
taken. If it's already a git repo with no remote, keep its history and skip
`git init` later.

The repo name is the folder name (`bbatn-wp`). Flag any single file over
50 MB, since GitHub warns at 50 MB and rejects files over 100 MB.

## Step 2: Credential check

The repo is private but will hold client material, so nothing that grants
access may go in. Look for:

- `.env`, `wp-config.php`, `.mcp.json`, `*.sql`, `*.sql.gz`, `auth.json`,
  private keys (`*.pem`, `id_*`)
- WordPress application passwords: six groups of four alphanumerics
  separated by spaces
- `password`, `secret`, `token`, `api_key`, `Bearer`, `Authorization` in text
  files. Use `/usr/bin/grep -rIniE` because the shell's `grep` is ugrep, which
  rejects context patterns like `.{0,50}`. Read each hit in context. Saved
  HTML pages are full of harmless strings like `showPassword`.

Anything that holds a real credential goes in `.gitignore`. If the folder
needs it to work, tell the user how to recreate it on the other machine
instead of committing it.

Client documents, staff data and contact details are fine in a private repo.
Mention that they're included so the repo is never made public by mistake.

## Step 3: Move auto-memory into docs/notes

The memory folder is
`~/.claude/projects/<encoded path>/memory/`, where the encoded path is the
absolute folder path with every `/` replaced by `-`
(`/Users/mike/WordPress/bbatn-wp` → `-Users-mike-WordPress-bbatn-wp`). Also
check `~/.claude/projects/` for other folders that end in the same project
name (`-Users-mike-Code-livelifecoach-wp`), because a project that moved can
leave memory under its old path. Ask before merging those in.

If the folder has no memory files apart from `MEMORY.md`, skip to Step 4.

Read `MEMORY.md` and every memory file. Then sort them:

- **Project-specific** (client context, site decisions, this site's quirks):
  move to `docs/notes/`.
- **General Bricks or MCP behavior** that would apply to any site: suggest
  adding it to `~/.claude/bricks-guidelines.md` (MCP Gotchas, a symlink into
  `~/dotfiles`) instead, in one line, and ask. If the user would rather keep
  it with the project, move it to `docs/notes/` like the rest.
- **Not about the project** (the user's own preferences): leave it in memory
  and say so.

For each note that moves, write `docs/notes/<slug>.md` with the same slug:

- Drop the YAML frontmatter.
- Start with `# <Title>` using the title from the `MEMORY.md` index entry.
- Keep the body as written, including the **Why:** and **How to apply:**
  lines.
- Turn `[[slug]]` links into relative links: `[Title](slug.md)`. A link to a
  memory that isn't moving becomes plain text.

Add a Project Notes section to the project `CLAUDE.md`, after Conventions
and before Project Overview. If the section already exists, add to its list.
Base the hooks on the `MEMORY.md` entries.

```markdown
## Project Notes

Durable project knowledge lives in `docs/notes/`, one fact per file, so it syncs through git across machines. Save new notes there, not in Claude's auto-memory, and add a line to this list.

- [Title](docs/notes/slug.md): one-line hook
```

If one note governs copy or design (a client's direction, for example), add
a sentence telling Claude to read it before that kind of work.

Finally, delete the moved memory files and replace `MEMORY.md` with one
line, so a session that still checks memory is sent to the repo:

```
- Project notes for this site live in the repo at docs/notes/ (listed in CLAUDE.md); save new ones there, not here.
```

## Step 4: .gitignore

Always include:

```
.DS_Store
.claude/settings.local.json
```

Add anything Step 2 flagged. Commit `.claude/settings.json` (shared
permissions) and `CLAUDE.md`.

The global `~/.gitignore_global` also applies, and it drops archives
(`*.zip`, `*.gz`, `*.tar`, ...) and `*.log` without a word. After `git init`
and `git add -A`, list what got ignored:

```sh
git ls-files --others --ignored --exclude-standard
```

Ignore `.DS_Store` and `settings.local.json` in that list. Anything else (a
Bricks transfer package is a zip) goes in the Step 5 summary with a choice:
force-add it with `git add -f`, or leave it out. If it's left out and
`CLAUDE.md` refers to it, say there that the file exists only on this
machine.

## Step 5: Confirm

Show the user, briefly:

- What will be committed (folder-level summary, total size)
- What's ignored and why, including anything the global gitignore dropped
- Which notes moved, which stayed in memory, and any guideline suggestions
- Anything client-sensitive that's included

End with a question in its own paragraph naming the action and target, for
example: "Want me to create the private repo nissicreative/bbatn-wp and push
this folder to it?"

## Step 6: Create and push

```sh
git init -q -b main          # skip if already a repo
git add -A
git status --short           # check nothing ignored slipped in
git commit -q -m "Initial commit: <site> workspace, docs and project notes"
gh repo create nissicreative/<name> --private --source=. --remote=origin --push
gh repo view nissicreative/<name> --json visibility,url --jq '"\(.url) \(.visibility)"'
```

Check that the visibility is `PRIVATE` and that `git status -sb` shows `main`
tracking `origin/main`.

## Step 7: Report

Give the repo URL and what moved. Then list what the other machine needs,
since none of it comes with the repo:

- Clone the repo to the same path (`~/WordPress/<name>`).
- Add the site's MCP server again from inside that folder, using the
  `claude mcp add <server> -s local ...` command from the `bricks-init`
  skill, with the site's application password. The server name is in the
  project `CLAUDE.md`.
- Dotfiles (`install.sh`) and the bricks-skills clone at
  `~/.bricks/skills/bricks-skills` are one-time setup per machine. Mention
  them only if the user hasn't set up that machine yet.

Remind the user to pull before starting a session and push after, since
`CLAUDE.md` and `docs/notes/` change as they work.
