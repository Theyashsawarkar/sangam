# Changelog

Newest first.

## v2.5.1 -- 2026-12-20

- Fixed: a big PR (a 3,600-line one) could not be merged or reviewed: its whole diff went to the approval popup in one environment variable, and Linux won't start a program when one is over 128 KiB ("Argument list too long"), so no popup opened and nothing happened. The popup now gets the first 100 KB of the diff, with a line saying it was cut.
- **Security: what GitHub sends can't drive your terminal.** A PR's title, body, comments or branch name could carry terminal escapes (redrawing the popup to show another PR) or Unicode that reverses how text reads; every `gh` answer is cleaned of control characters and bidi overrides on its way in.
- Without tmux and with an older ekatva (no `sangam-ask`), sangam no longer waits 10 minutes for a phone that can't answer.
- The approval tests wait for the popup to draw instead of a fixed pause (they failed now and then on a busy machine).
- Fixed: an answer from the popup and one from the phone at the same moment could mix (the phone's method or text with the popup's yes), and the popup could show "Approved" for a request already answered the other way. The first answer now takes a claim (`mkdir claimed`: one of them only), whoever it is: the popup, the phone, the notification's buttons or the timeout; a later one changes nothing and the popup says where it was answered.
- Fixed: the popup stayed open after the phone answered if its diff or editor was open, or if the phone answered before it drew; it closes and says so, and says *Answered elsewhere* when sangam is done with the request.
- Fixed: without tmux, the Approve / Decline notification stayed for 10 minutes after the phone answered; it closes now.
- Fixed: with ekatva installed but its service down, sangam waited the full 10 minutes for a phone that couldn't answer; it answers at once (no way to ask) instead.
- **Comments and reviews on your phone too**: `pr_comment` and `pr_review` also go to ekatva's phone when it runs, with the text and who gets notified; text edited on the phone is what gets posted (as `e` in the popup).
- **Answer a merge on your phone** (with [ekatva](https://github.com/Theyashsawarkar/ekatva), optional): when ekatva runs, `pr_merge` also sends the request to the phone (`ekatva sangam-ask`), with the branches, the latest commit and every check; the first answer, phone or popup, wins. The phone can choose Squash merge instead of the method the agent asked for, and sangam merges that way. Answered on the phone, the popup says so ("Approved on your phone") and closes. Without ekatva nothing changes.
- Website: pranali joins the family list in the footer; the site builder passes ruff.
- The website, closer to Vayu's own: the tool's screenshot blurred behind the page, a centred hero with the logo and the verse, the page you're on as the white pill, glass "On this page" and footer panels, releases as cards. No glow behind the logo, no coloured line beside the verse.
- The website has Vayu's Spatial look: graphite glass, a floating navigation bar, near-white for links and the main button, and the tool's own colour only as its signature (the logo's glow, the shloka's line, the release dots). No more all-caps labels.

## v2.5.0 -- 2026-11-09

- **Vim keys with `Space` as the leader**, grouped like every Vayu tool:
  `Space p` the PR (`m` merge, `a` approve, `r` request changes, `c`
  comment, `x` close, `d` draft), `Space g` go to (`b` check out the
  branch, `a` account), `Space f` filter (`f` the list, `s` state, `a`
  open ↔ all, `g` search GitHub, `c` clear it), `Space t 1..9` sections,
  `Space y y` copy, `Space o b` browser, `Space ,` sections (`s` menu, `e`
  file), `Space r` reload, `Space ?` keys, `Space q` quit.
  - After `Space` (or `g`) a footer shows the keys that can follow
    (which-key); `Esc` cancels.
  - `Space Space` opens a palette of every leader action.
  - `gg` goes to the first PR (a single `g` used to), `H` / `L` switch
    sections (`h` / `l` still do), `r` reloads (`R` still does), `o`
    opens the browser (`b` still does).
  - **Moved:** `m` `a` `c` `x` `d` `u` `s` `f` and the old `r` / `o`. For
    this release, an old key does nothing and the footer says where it
    went.
- **Confirming is `y` everywhere:** merging asks "`y` merges, any other key
  cancels" (it was `Enter`), deleting the branch afterwards is `y` (it was
  the default), closing, reopening and checking out take `y`, and the
  agent approval popup no longer takes `Y`.
- `tests/keys.sh` checks what every key and prefix does; `make check` runs it.
- **Fixed:** since 2.3.0 the PR actions (merge, approve, request changes,
  comment, close, checkout, draft) did nothing: the approval popup's own
  `action` helper replaced them. It is `answer_chip` now.
- **Fixed:** a section with an empty account (`Mine | | author:@me`, as
  the default file has) lost its search and used it as the account.
- Every corner is rounded: the website's callouts.

## v2.4.2 -- 2026-11-04

- `sangam --version` says the right version: v2.4.1 went out still saying 2.4.0.

## v2.4.1 -- 2026-11-03

- The keys' wording matches what the keybinding search accepts.
- A logo and a shloka at the top of the README and the website: every Vayu tool has them now.

## v2.4.0 -- 2026-11-03

- **The approval popup now has everything its design shows.**
  - A comment lists who gets notified (the author, the reviewers, anyone it
    tags), and its text shows as GitHub shows it: headings without their `#`,
    `code` and @tags marked.
  - A review says "wants to request changes as you", shows "This review" and
    when it replaces your earlier approval, and which author it notifies.
  - A merge numbers what happens next ("1. main gets one new commit, 2. the
    branch is deleted, 3. #143 retargets to main"); its method says how many
    commits land.
  - A merge that isn't ready says what's stopping it: each failed check with
    when it failed ("l opens the log"), who a review waits for, conflicts.
    For auto-merge, what happens if you approve ("when the check passes and
    priya approves, GitHub merges it").
  - Short labels ("not ready: 1 check failed", "moves 1 stacked PR").
  - The answers as the design names them ("Edit first", "View the diff",
    "Open on GitHub", "Open the failed log"), on two rows when one is too
    narrow, with a hint at the right ("Enter does nothing here" for a merge).
- **A moment after you answer**: "✓ Approved: it merges into main now",
  "✗ Declined: nothing was done", or "Expired: no answer in 10 minutes", then
  the popup closes. The agent has the answer already; it doesn't wait for this.

## v2.3.2 -- 2026-11-03

- **An agent's server started before an update showed a broken popup** ("an
  agent wants to merge-merge…", the details as raw text). Each tool call now
  runs in a fresh sangam, so a running server always uses the current code; and
  requests from servers older still are read into the new screen in full.
- Fixed: the last label and the last detail row (often "As") didn't show; the
  countdown could run into the border; a review read "request changes #29";
  long values were cut without "…".

## v2.3.1 -- 2026-11-03

- Fixed: an agent's `sangam mcp` started before 2.3 and still running opened the
  new popup with almost nothing on it. It now shows everything the request has.

## v2.3.0 -- 2026-11-02

- **A new approval popup**: one sentence says who wants what, then what you
  asked, then labels for what's at stake. The details sit beside the exact
  text, or for a merge what's ready and what isn't, the commits that land and
  what follows. The action says what it does ("Merge into main"). The border
  turns red for a merge, and it says plainly when a PR isn't ready.
- **Fixed: the popup flickered.** It cleared and redrew everything each second
  for the countdown. Now it draws once and rewrites only the countdown; a test
  fails if it ever clears the screen while waiting.
- New keys: `d` views the diff, `l` opens a failed check's log, `b` opens the
  PR, `u` undoes your edit, `j`/`k` scroll. Your edit is marked.
- A key pressed as the popup opens (you were typing elsewhere) can't answer it.
- `make check` runs the popup on a throwaway tmux server (`tests/approve.sh`),
  with a fake gh: nothing reaches GitHub.

## v2.2.0 -- 2026-11-02

- **A clearer approval popup**: who asks (the agent's name from MCP), what
  it wants as one sentence, what's at stake, the agent's reason (a new
  optional `why` on `pr_comment`, `pr_review` and `pr_merge`), and for a
  merge the commits that land and what follows. A countdown shows when no
  answer becomes a no.
- **The merge screen** says first whether the PR is ready to merge, and
  shows what follows a merge (branch deletion, stacked PRs moving to the
  base).
- Fixed: an agent's merge with the merge-commit method was shown as
  "merge-merge".

## v2.1.1 -- 2026-10-27

- ShellCheck clean again (the merge tool builds its gh flags as an array).

## v2.1.0 -- 2026-10-27

- **For AI agents**: `sangam mcp`, an MCP server, and `sangam call <tool>
  [json]`, the same tools as commands. Agents can list and search PRs (a
  query, one of your sections, or all of them), read a PR (checks, reviews,
  files, comments, inline review comments) and its diff, and see the counts
  (`pr_counts`, what a status bar shows). Commenting, reviewing and merging
  wait for your approval in a tmux popup (`y` approve, `n` decline, `e`
  edit the text first), or a desktop notification without tmux; no answer in
  10 minutes is a no. Other people's text reaches the agent inside
  `<untrusted>` blocks.
- Agents use the account you picked with `u` (the one sangam opens on),
  else gh's active one.
- **Tells a status bar when PRs change**: after a merge, review, comment,
  close or draft toggle (yours or an agent's) and whenever it reloads lists,
  sangam writes the time to `~/.cache/sangam/changed`, so a bar showing PR
  counts can recount at once instead of on its next poll.
- Temp files of fetches cut short (closing the popup mid-fetch) no longer
  pile up in the cache: sangam clears ones older than 10 minutes on start.

## v2.0.2 -- 2026-10-21

- **Follows your theme**: with [varna](https://github.com/Theyashsawarkar/varna)
  installed, sangam takes the current theme's colours (fzf's list and
  borders, the PR state badges, review states, section tabs, the commit line
  and the key sheet) instead of its fixed palette; without it, nothing
  changes. All colours now come from one place at the top of the script.

## v2.0.1 -- 2026-10-21

- A website (GitHub Pages, https://theyashsawarkar.github.io/sangam/): the README as a home page, the
  changelog, and architecture decision records (`docs/adr/`), built from these files by
  `scripts/build-site.py`; CI checks the site is up to date.

## v2.0.0 -- 2026-10-19

tmux-gh-pr is now **sangam**: a command-line tool first, a tmux popup
second.

- `sangam` runs in any terminal, inside tmux or not, like lazygit. Its
  layout runs on a private tmux server (own socket, `-f /dev/null`, so
  none of your tmux config applies) that goes away when you quit.
- New commands: `sangam doctor` (checks every dependency and its minimum
  version, the GitHub sign-in and the optional tools), `sangam -C <dir>`,
  `--help`, `--version`. Starting without a required tool or a gh sign-in
  says what's missing instead of failing later.
- Install it with a per-user installer (`install.sh`, curl | bash, no
  root), `make install`, or an Arch PKGBUILD (`packaging/arch`). The repo
  is still a TPM plugin: `sangam.tmux` binds the popup key.
- **Breaking:** tmux options are `@sangam-key`, `@sangam-width`,
  `@sangam-height`, `@sangam-title`, `@sangam-launcher` (were `@gh-pr-*`).
  The TPM line is `set -g @plugin 'Theyashsawarkar/sangam'`.
- Sections live in `~/.config/sangam/sections` and the cache in
  `~/.cache/sangam`; an existing `~/.config/gh-pr/sections` is copied
  over on first run.
- The popup's key closing it now works through the private server: it
  takes your tmux prefix and the configured key. The key sheet (`?`) shows
  the real combination (e.g. "or Ctrl+a G").
- Fixed: on a cold cache the preview could show "mv: cannot stat ..."
  when it and the background prefetch fetched the same PR at once (they
  shared one temp file). Every fetch now writes its own temp file.
- Notifications carry the sangam icon and app name; the editor falls back
  to `vi` (was `nvim`) when neither `VISUAL` nor `EDITOR` is set.
- A logo (two streams meeting: a sangam, a merge), a full README with
  install steps, requirements, every feature, key and option, and
  troubleshooting, and CI (ShellCheck, syntax, CLI, `make install`).

## v1.0.0 -- 2026-10-19 (as tmux-gh-pr)

- First release as its own plugin. It started as `gh-pr.sh` inside
  [Vayu](https://github.com/Theyashsawarkar/vayu)'s tmux config (its full
  history up to here is in Vayu's CHANGELOG, 2026-10-16) and moved out so
  it can be installed, tested and upgraded on its own.
- `gh-pr.tmux`: a TPM entry point that binds the key (`@gh-pr-key`,
  default `G`; the same key inside the popup closes it), with options for
  the popup's size, title and an optional launcher of your own.
- Works off Vayu: links are copied with whichever of wl-copy, xclip and
  pbcopy works (else tmux's buffer), notifications fall back to a tmux
  message without notify-send, and the key sheet shows the configured key.
