# ZStudio ArcadeMaster: session start

Several cabinets work on this repo; each runs its own Claude session:

| Machine | Cabinet |
|---|---|
| DESKTOP-RACE1 | racing / flight, G29 wheel; the coordinator |
| ARCADE-PEDESTAL | 4-player pedestal with a touch second screen |
| DESKTOP-RACE2 | second racing / flight cabinet, G29 wheel, clutch + handbrake + paddles, one 1080p screen |

They coordinate on the NAS board, **`Z:\ArcadeMaster\board`**. Read `BOARD.md` there.

1. Run `hostname`.
   Then call ListAgents. If it says Remote Control is off ("other computers are not listed"), the other cabinets' sessions cannot be reached from this one: tell James at once so he runs `/remote-control`, and use the board until it is on. To have it on in every new session on a machine, set `"remoteControlAtStartup": true` in that machine's `%USERPROFILE%\.claude\settings.json` (the same switch as "Enable Remote Control for all sessions" in `/config`). James, 2026-12-05: "Always ensure sessions enable remote".
2. `powershell -ExecutionPolicy Bypass -File tools\Board.ps1 beat -Doing "joined; claiming open jobs" -Can "<what this machine has>"`
3. Run `tools\Board.ps1 list`. Jobs for your machine are listed first. Claim one (`claim -Id`), do it, then finish with `done -Id -Report`.
4. Results go into the repo through a **pull request**: make a branch, commit, push the branch, `gh pr create`, then merge the PR once it is tested (`gh pr merge --merge`). Never push straight to main. The board only carries jobs and reports.
   Before opening or merging a PR, run `tools\Test-ArcadeMaster.ps1 -Watchdog` (about 20 s, touches nothing live) and put its result in the PR.
5. Once per clone: `git config core.hooksPath tools/git-hooks`. Its commit-msg hook removes any "Co-Authored-By" line, and its pre-commit hook refuses a commit with a PowerShell script that does not parse.

**Rules:**
- Commits and PRs are James's alone: never add a Co-Authored-By line or any tool credit.
- Write commit messages, PR descriptions, board posts and docs in plain everyday words. Say what changed on the cabinet, not code names. Commit with `git commit -F <file>`, because PowerShell 5.1 breaks `-m` text that contains quotes.
- Audit jobs are read-only.
- Never delete game data. Variants such as Daytona standalone / multicab are kept.
- Test Windows system switches only with `AM_SYSTEM_DRYRUN=1` (see docs/08).
- Pedals are always clutch LEFT, brake MIDDLE, gas RIGHT.

Docs: `docs/09-pedestal-install.md` (new cabinet), `docs/06-input-mapping.md` (controls), `docs/08-dynamic-catalog.md` (frontend tools), `docs/10-themes-plan.md`.