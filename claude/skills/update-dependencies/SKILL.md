---
name: update-dependencies
description: >
    Upgrade a project's Composer and npm dependencies to their latest versions
    — including major versions, as if running `composer require` / `npm install
    pkg@latest` for every direct package — while verifying the app still works.
    Surveys outdated packages, applies safe updates in one batch, then attempts
    each major upgrade individually with upgrade-guide research and code fixes,
    pausing for review before committing it. Use whenever the user asks to
    "update dependencies", "run composer updates", "upgrade packages", "bump
    everything to latest", "check for outdated packages", "npm outdated", or
    mentions routine dependency maintenance on a Laravel, PHP, WordPress, or
    Vite project — even if they only mention one of Composer or npm.
---

# Update Dependencies

The goal is to bring every direct Composer and npm dependency to its latest
version, not just the latest version the current constraints allow. Plain
`composer update` / `npm update` only move within existing constraints, so
majors silently fall behind. This workflow closes that gap while keeping each
risky change isolated, reviewable, and easy to revert.

The shape of a run:

1. Preflight — clean tree, branch, baseline verification
2. Survey — classify every outdated package as safe or major
3. Safe batch — update within constraints, bump constraints, verify, commit
4. Majors — one at a time: research, upgrade, fix, verify, **pause for review**, commit
5. Report — what moved, what didn't, and why

## Step 1 — Preflight

Check `git status`. If the working tree has uncommitted changes, stop and ask
the user how to proceed — mixing their in-progress work into dependency commits
makes both harder to review and revert.

Create a branch from the project's main integration branch (read the project
CLAUDE.md for branching conventions; default to `main`):
`chore/dependency-updates-YYYY-MM-DD`. If the user is on another feature
branch, ask whether to branch from there or from main.

**Use the right runtimes.** On machines with Laravel Herd, use Herd's PHP and
Node rather than global binaries — the global Node may be far too old. The
survey script (Step 2) prints the Herd Node `bin` directory it resolved from
`.nvmrc`; prefix npm commands with it for the rest of the run:

```bash
PATH="<node bin from survey>:$PATH" npm ...
```

**Establish a baseline before changing anything.** Run the verification suite
(see "Verification" below) on the untouched branch and note any failures.
Without a baseline, a pre-existing broken test looks like an upgrade
regression and sends you chasing the wrong thing. If the baseline fails, tell
the user and ask whether to continue.

**Read project context.** Check the project CLAUDE.md for:

- A `Dependency Holds` section (format below). Held packages are never
  moved across a major boundary; report them as held with their reason.
- Companion apps, shared databases, or cross-app queues. Framework, queue,
  or serialization-related majors (e.g. `laravel/framework`, Horizon,
  anything that changes job payloads or cache/session formats) may need to
  move in lockstep with those apps — flag them in the pause for review.

Hold list format the survey script understands:

```markdown
## Dependency Holds

- `easypost/easypost-php` — stay on ^8 until the v2 API migration ships
- `vite` — held at 7 until laravel-vite-plugin 3 supports our SSR setup
```

## Step 2 — Survey

Run the bundled script from the project root:

```bash
php ~/.claude/skills/update-dependencies/scripts/outdated.php
```

It runs `composer outdated --direct` and `npm outdated`, and groups each
package as:

- **Safe** — latest version satisfies the existing constraint.
- **Major** — latest is outside the constraint (for `0.x` packages this
  includes minor bumps, since `^0.7` excludes `0.8`).

It also flags `dev`, `HELD`, and `ABANDONED` (with a suggested replacement
when Composer knows one). Pass `--json` if you need structured output.

If the script reports an error for Composer, the usual cause is missing auth
for a private repository (e.g. Flux Pro). Stop and tell the user — don't try
to configure credentials yourself.

Show the user the survey summary before proceeding, briefly.

## Step 3 — Safe batch

These are low-risk and go in one commit.

**Composer:**

```bash
composer update -W
composer bump
```

`composer bump` raises the lower bound of each constraint in `composer.json`
to the installed version, so the manifest reflects reality and nobody can
accidentally resolve back to an older release. (For published libraries —
`"type": "library"` — skip `bump`; libraries should keep wide constraints for
their consumers.)

**npm:**

```bash
npm update --save
```

`npm update --save` sometimes leaves a range unbumped when the package is
also a nested dependency (e.g. `tailwindcss` under `@tailwindcss/vite`).
Compare `package.json` against `npm ls <pkg>` and bump stragglers with
`npm install -D pkg@^<installed>`.

Then run the verification suite. If anything fails, find which package caused
it (check the lock diff, bisect by pinning if needed), fix it if the fix is
straightforward, or hold that package back and note it for the report.

**Post-update housekeeping:**

- If `laravel/boost` is installed, run `php artisan boost:update` — its
  guidelines and skills are version-aware and go stale otherwise. Review
  what it changed (`git status`): Boost releases can add or remove skills
  and change which file each agent's guidelines are written to (2.10 moved
  Claude Code from `CLAUDE.md` to `AGENTS.md`). If a guidelines file the
  agent reads was left stale, ask the user how to handle it.
- If `laravel/pint` moved, run `vendor/bin/pint --format agent`. If it
  reformats files, commit that separately ("Apply Pint X.Y formatting") so
  style churn doesn't hide inside the dependency commit.

Commit the lock files, manifests, and any Boost-generated files. Match the
repository's commit message style (check `git log --oneline -10`), e.g.
"Update Composer and npm dependencies within existing constraints". Follow any
user or project rules about commit trailers.

## Step 4 — Majors

Handle majors one at a time (or one coupled group at a time) so each lands as
its own reviewable, revertable commit. Skip held packages.

**Order:** dev tooling first (test frameworks, formatters, build tools), then
runtime packages, framework last. Tooling upgrades are lower-risk and a
working test suite on the new version makes the later runtime upgrades safer
to verify.

**Couple what must move together.** Some majors only resolve as a set, and
attempting them individually just produces conflicts. Common groups:

- `pestphp/pest` + `pestphp/pest-plugin-*` + `phpunit/phpunit`
- `livewire/livewire` + `livewire/flux` + `livewire/flux-pro`
- `laravel/framework` + first-party `laravel/*` packages that pin it
- `vite` + `laravel-vite-plugin` + `@tailwindcss/vite`

When unsure, run `composer why-not vendor/package N.0` or check the package's
peer dependencies — the output tells you what else has to move.

### For each major (or group)

**a. Research before touching anything.** Understand what breaks:

- For Laravel ecosystem packages, use Laravel Boost's `search-docs` tool
  (e.g. queries like `["upgrade guide", "upgrading"]`) — it returns
  version-specific docs.
- Otherwise, find the package's `UPGRADE.md`, `CHANGELOG.md`, or GitHub
  release notes (`composer show vendor/pkg --latest` gives the source URL;
  `npm view pkg repository.url` for npm) and fetch them.
- Note removed/renamed APIs, config changes, new minimum PHP/Node versions,
  and changed defaults. Then grep the codebase for each affected API so you
  know the actual blast radius, not just the theoretical one.

**b. Upgrade:**

```bash
composer require vendor/pkg:^N -W          # add --dev for require-dev packages
composer require --dev pkg-a:^N pkg-b:^M -W  # coupled group in one command
PATH="<node bin>:$PATH" npm install -D pkg@^N  # omit -D for dependencies
```

If resolution fails, run `composer why-not vendor/pkg N.0` (or read the npm
ERESOLVE output) to identify the blocker. Do **not** use
`--ignore-platform-reqs`, `--force`, `--legacy-peer-deps`, or edit
`config.platform` / the `php` constraint to get past it — those hide real
incompatibilities that will surface in production. A blocked major is a
legitimate outcome: revert (`git checkout -- composer.json composer.lock
package.json package-lock.json` then `composer install` / `npm ci`) and
record the blocker for the report.

**c. Fix and verify.** Apply the code changes the upgrade guide calls for and
any the test suite surfaces. Run the full verification suite. For framework
majors, also compare against the framework's skeleton changes for that
version (config files, bootstrap, default middleware) — upgrade guides
sometimes assume you'll pick those up.

Keep fixes minimal and specific to the upgrade. This isn't the moment for
unrelated refactors, even ones the new version makes possible — mention those
as opportunities in the report instead.

**d. Pause for review.** Before committing, stop and present:

- Package(s) and versions (from → to)
- Key breaking changes from the upgrade guide and which ones affected this
  codebase
- Files changed, with a one-line reason each
- Verification results (compared against baseline)
- Anything uncertain: behavior changes tests don't cover, companion-app
  coordination concerns, changed defaults you chose to accept or override

Then ask the user (use AskUserQuestion when available) to choose: **commit**,
**revise** (they give direction), **revert** (drop this major, record it as
deferred), or **commit and stop** (skip remaining majors). Wait for the answer
— the whole point of this pause is that majors can change behavior in ways
only the user can judge.

**e. Commit** on approval, one commit per major/group, e.g. "Upgrade Pest to
v5 and PHPUnit to v13".

## Verification

Discover what the project actually has rather than assuming:

- **Tests:** `php artisan test --compact` (Laravel) or `vendor/bin/pest` /
  `vendor/bin/phpunit`; check `composer.json` scripts for a `test` script.
- **Frontend build:** `npm run build` if `package.json` has a build script.
  A successful Vite build catches most frontend dependency breakage. After
  a Vite major, also start the dev server in the background and request
  `/@vite/client` (Herd serves it over https on the site's domain), then
  stop it and delete `public/hot`.
- **Boot check (Laravel):** `php artisan about` — catches service provider
  and config errors that tests with a narrow scope can miss.
- **Static analysis / linting:** run PHPStan/Larastan, ESLint, etc. if the
  project has them configured.

Pass `--no-ansi` to Composer and Artisan commands whose output you read —
the colored dot-leaders from `package:discover` otherwise bury the useful
lines.

Report results relative to the baseline: "all passing", "same 2 pre-existing
failures", or "new failure in X".

## Step 5 — Report

End with a concise summary:

```markdown
## Dependency update — <date>

Branch: `chore/dependency-updates-YYYY-MM-DD` (N commits, not pushed)

**Safe updates** — N Composer, M npm packages (notable: laravel/framework
13.26 → 13.33, ...)

**Majors applied**
- pestphp/pest 4 → 5, phpunit/phpunit 12 → 13 — <one-line summary of changes>

**Deferred / blocked**
- vite 7 → 8 — blocked: laravel-vite-plugin 2.x requires vite ^7
- easypost/easypost-php — held (per CLAUDE.md: <reason>)

**Worth a look**
- Abandoned packages, suggested replacements, follow-up opportunities
```

Don't push or open a PR unless the user asks.
