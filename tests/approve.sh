#!/usr/bin/env bash
# The approval popup, on a throwaway tmux server with a request made by hand
# (no gh, nothing real): what it shows, that it fits any size, that it stays
# still while the countdown runs, and what each key answers.
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
sock=sangam-test-$$
t() { tmux -L "$sock" -f /dev/null "$@"; }
tmp=$(mktemp -d)
trap 't kill-server 2>/dev/null; rm -rf "$tmp"' EXIT
fails=0
fail() { echo "FAIL: $1"; fails=$((fails + 1)); }

request() {  # request <name>: a merge request in $tmp/<name>
  local d=$tmp/$1; mkdir -p "$d"
  printf 'Claude Code' >"$d/who"; printf 'merge the checkout fix' >"$d/why"; date +%s >"$d/since"
  printf 'Merge' >"$d/kind"; printf 'acme/shop#142' >"$d/ref"; printf 'danger' >"$d/tone"
  printf 'squash and merge into' >"$d/say"; printf 'main' >"$d/target"; printf '' >"$d/after"
  printf 'Merge into main' >"$d/action"; printf 'Fix rounding in the checkout total' >"$d/title"
  printf 'bad\tlands on main\nplain\tundo is a revert\n' >"$d/chips"
  printf 'H\tReady to merge\nF\t✓\tChecks: 14 of 14 passed\nF\tFrom\tfix/rounding\nF\tInto\tmain\n' >"$d/facts"
  seq -f 'commit line %g' 1 60 >"$d/frame"
  printf 'https://example.com/pr' >"$d/url"; printf '' >"$d/log"
  printf 'diff --git a b\n' >"$d/diff"
}
stop() { t kill-server 2>/dev/null; while t has-session 2>/dev/null; do sleep .1; done; sleep .2; }
open() {  # open <name> <w> <h>
  stop
  t new -d -s o -x "$2" -y "$3" "env -u TMUX SANGAM_ASK='$tmp/$1' bash '$here/bin/sangam' --approve-ui; sleep 30"
  # Until it has drawn (its countdown is the last thing drawn), not a guess
  # at how long that takes on a busy machine.
  for _ in $(seq 40); do t capture-pane -p -t o 2>/dev/null | grep -q 'is a no\|no answer' && break; sleep 0.1; done
  sleep 0.3
}
screen() { t capture-pane -p -t o; }
# drawn: waits until the popup has drawn (its countdown comes last), at most 4 s.
drawn() { for _ in $(seq 40); do t capture-pane -p -t o 2>/dev/null | grep -q 'is a no\|no answer' && break; sleep 0.1; done; sleep 0.3; }

request show; open show 150 40
s=$(screen)
for want in "sangam · approve a merge" "acme/shop#142" "Claude Code wants to squash and merge into main" 'You asked: "merge the checkout fix"' \
    "lands on main" "Ready to merge" "✓ Checks: 14 of 14 passed" "Fix rounding in the checkout total" "commit line 1" "Merge into main" "Decline" "is a no" \
    "View the diff" "Open on GitHub" "Enter does nothing here"; do
  grep -qF "$want" <<<"$s" || fail "missing: $want"
done

# stays still: after the first draw only the countdown is written
t pipe-pane -t o -o "cat >>'$tmp/raw'"; sleep 3.5; t pipe-pane -t o
if grep -qaF $'\e[2J' "$tmp/raw"; then fail "it cleared the screen while waiting (flicker)"; fi
n=$(wc -c <"$tmp/raw"); [ "$n" -lt 400 ] || fail "wrote $n bytes in 3.5s while waiting, should be just the countdown"

# j scrolls the frame, without clearing either
: >"$tmp/raw"; t pipe-pane -t o -o "cat >>'$tmp/raw'"; t send-keys -t o j j j; sleep .5; t pipe-pane -t o
grep -qaF $'\e[2J' "$tmp/raw" && fail "scrolling cleared the screen"
grep -qF "commit line 4" <<<"$(screen)" || fail "j didn't scroll"

# any size: nothing past the edge, no error, the answers still there at a sane size
for size in "200 60" "120 30" "90 24" "70 20" "50 16" "30 10"; do
  set -- $size; request "s$1"; open "s$1" "$1" "$2"; s=$(screen)
  grep -q "syntax error\|bad substitution\|command not found\|unbound" <<<"$s" && fail "$size: an error on screen"
  [ "$(wc -l <<<"$s")" -le "$2" ] || fail "$size: too tall"
  [ "$1" -ge 50 ] && { grep -qF "Decline" <<<"$s" || fail "$size: no Decline"; }
done

# resize: redraws at the new size
request rz; open rz 120 30; t resize-window -t o -x 150 -y 40; sleep 1.4
grep -qF "Merge into main" <<<"$(screen)" || fail "resize lost the answers"

# the answers
answer() {  # answer <name> <keys...> -> the answer file
  local n=$1; shift; request "$n"; open "$n" 120 30; t send-keys -t o "$@"; sleep .5; cat "$tmp/$n/answer" 2>/dev/null
}
[ "$(answer a1 y)" = yes ] || fail "y didn't approve"
[ "$(answer a2 n)" = no ] || fail "n didn't decline"
[ "$(answer a3 Escape)" = no ] || fail "Esc didn't decline"
[ -z "$(answer a4 Enter)" ] || fail "Enter answered"
[ -z "$(answer a5 x)" ] || fail "x answered"

# after the answer: a moment saying what it did (the answer is written first)
result() {  # result <name> <keys> -> the screen just after
  request "$1"; stop
  t new -d -s o -x 100 -y 24 "env -u TMUX SANGAM_RESULT_SECS=3 SANGAM_ASK='$tmp/$1' bash '$here/bin/sangam' --approve-ui; sleep 30"
  sleep 1.2; [ -n "$2" ] && t send-keys -t o "$2"; sleep .6; screen
}
s=$(result r1 y); grep -qF "✓ Approved" <<<"$s" && grep -qF "It merges into main now." <<<"$s" || fail "no Approved screen"
s=$(result r2 n); grep -qF "✗ Declined" <<<"$s" && grep -qF "Claude Code has been told" <<<"$s" || fail "no Declined screen"
request r3; echo $(($(date +%s) - 599)) >"$tmp/r3/since"; stop
t new -d -s o -x 100 -y 24 "env -u TMUX SANGAM_RESULT_SECS=3 SANGAM_ASK='$tmp/r3' bash '$here/bin/sangam' --approve-ui; sleep 30"; sleep 2.2
s=$(screen); grep -qF "Expired: no answer in 10 minutes" <<<"$s" && grep -qF "Counted as a no" <<<"$s" || fail "no Expired screen"
[ "$(cat "$tmp/r3/answer" 2>/dev/null)" = no ] || fail "expiry isn't a no"

# a key pressed as it opens (you were typing) doesn't answer
request early; stop
t new -d -s o -x 120 -y 30 "env -u TMUX SANGAM_ASK='$tmp/early' bash '$here/bin/sangam' --approve-ui; sleep 30"
sleep .15; t send-keys -t o y; sleep 1
[ -z "$(cat "$tmp/early/answer" 2>/dev/null)" ] || fail "a key typed as it opened answered"

# with text: the edit is marked, u undoes it
request ed; printf 'hello there' >"$tmp/ed/text"; cp "$tmp/ed/text" "$tmp/ed/orig"; rm -f "$tmp/ed/frame"
printf '#!/bin/sh\nprintf "my words" >"$1"\n' >"$tmp/ed.sh"; chmod +x "$tmp/ed.sh"
stop
t new -d -s o -x 120 -y 30 "env -u TMUX EDITOR='$tmp/ed.sh' SANGAM_ASK='$tmp/ed' bash '$here/bin/sangam' --approve-ui; sleep 30"
sleep 1.2; t send-keys -t o e; sleep 1
s=$(screen); grep -qF "edited by you" <<<"$s" || fail "no sign of the edit"
grep -qF "my words" <<<"$s" || fail "the edit isn't shown"
grep -qF "Undo my edit" <<<"$s" || fail "no undo offered"
grep -qF "Edit again" <<<"$s" || fail "no Edit again after an edit"
t send-keys -t o u; sleep .6
s=$(screen); grep -qF "hello there" <<<"$s" || fail "u didn't undo"
grep -qF "edited by you" <<<"$s" && fail "u left the label"

# The oldest servers (before 2.2) wrote only what and details: the popup still
# reads the merge out of them (the screenshot that found this: "merge-merge").
oldest=$tmp/oldest; mkdir -p "$oldest"; printf 'merge-merge acme/shop#29' >"$oldest/what"; date +%s >"$oldest/since"
printf 'Fix the follow-ups\nfeat/x → development · open\nmergeable: mergeable (clean) · review:  · checks: pass\nas sam\n' >"$oldest/details"
stop; t new -d -s o -x 150 -y 40 "env -u TMUX SANGAM_ASK='$oldest' bash '$here/bin/sangam' --approve-ui; sleep 30"; sleep 1.2
s=$(screen)
for want in "approve a merge" "acme/shop#29" "An agent wants to merge into development" "lands on development" "undo is a revert" \
    "Ready to merge" "✓ Checks: passed" "✓ No conflicts" "From     feat/x" "As       sam" "development gets it" "Merge into development"; do
  grep -qF "$want" <<<"$s" || fail "oldest request: missing $want"
done
grep -qF "merge-merge" <<<"$s" && fail "oldest request: shows merge-merge"
stop

# A request from an older sangam still running shows everything it has.
old=$tmp/old; mkdir -p "$old"; printf 'Claude Code' >"$old/who"; printf 'merge (squash) acme/shop#7' >"$old/what"
printf 'Fix the thing\nfix/x → main · open\nmergeable: mergeable (clean) · review: approved · checks: pass\nas sam\n' >"$old/details"; printf 'lands on main' >"$old/risk"; printf 'commits that land:\n  a1f3c09 Fix\n' >"$old/extra"; : >"$old/why"; date +%s >"$old/since"
stop; t new -d -s o -x 150 -y 40 "env -u TMUX SANGAM_ASK='$old' bash '$here/bin/sangam' --approve-ui 2>'$tmp/old-err'; sleep 30"; sleep 1.2
s=$(screen)
for want in "Claude Code wants to squash and merge into main" "lands on main" "Fix the thing" "As       sam" "a1f3c09" "✓ Review: approved" "Merge into main" "Decline"; do
  grep -qF "$want" <<<"$s" || fail "old request: missing $want"
done
[ ! -s "$tmp/old-err" ] || fail "old request: errors: $(cat "$tmp/old-err")"
stop
# ... and with text, which stays the text you can edit
printf 'hello team' >"$old/text"; rm -rf "$old/kind" "$old/answer" "$old/claimed"; date +%s >"$old/since"
t new -d -s o -x 150 -y 40 "env -u TMUX SANGAM_ASK='$old' bash '$here/bin/sangam' --approve-ui; sleep 30"; sleep 1.2
s=$(screen)
for want in "Fix the thing" "hello team" "Edit"; do grep -qF "$want" <<<"$s" || fail "old request with text: missing $want"; done
grep -qF "edited by you" <<<"$s" && fail "old request with text: shown as edited"
stop

# The tools build the request from what gh says. Fake gh, tmux and
# notify-send: nothing reaches GitHub or your tmux.
bin=$tmp/bin; mkdir -p "$bin"
cat >"$tmp/pr.json" <<'JSON'
{"title":"Fix search","state":"OPEN","isDraft":false,"mergeable":"MERGEABLE","mergeStateStatus":"BLOCKED","reviewDecision":"REVIEW_REQUIRED",
 "statusCheckRollup":[{"name":"results","workflowName":"e2e","conclusion":"FAILURE","status":"COMPLETED","completedAt":"COMPLETED_AT","detailsUrl":"https://example.com/log"},{"name":"unit","conclusion":"SUCCESS","status":"COMPLETED"}],
 "reviewRequests":[{"login":"arjun"}],"latestReviews":[{"author":{"login":"sam"},"state":"APPROVED"}],
 "headRefName":"fix/search","baseRefName":"main","author":{"login":"priya"},"additions":12,"deletions":3,"changedFiles":2,"url":"https://example.com/pr/9",
 "commits":[{"oid":"a1f3c09aaaa","messageHeadline":"Rank exact matches first"}]}
JSON
sed -i "s/COMPLETED_AT/$(date -u -d '-6 min' +%FT%TZ)/" "$tmp/pr.json"
cat >"$bin/gh" <<EOF
#!/bin/sh
case "\$1 \$2" in
  "auth status") echo "  Logged in to github.com account sam (keyring)"; echo "  - Active account: true" ;;
  "auth token") echo tok ;;
  "api "*) echo 9 ;;
  "pr view") cat "$tmp/pr.json" ;;
  "pr list") printf '#10' ;;
  "pr diff") echo "diff --git a/x b/x" ;;
  "pr merge"|"pr comment"|"pr review") echo "\$*" >>"$tmp/gh-writes" ;;
esac
EOF
cat >"$bin/tmux" <<EOF
#!/usr/bin/env bash
case "\$1" in
  list-clients) echo "1 /dev/pts/9" ;;
  display-popup)
    a="\$*"; d=\${a##*SANGAM_ASK=\'}; d=\${d%%\'*}
    rm -rf "$tmp/seen"; cp -r "\$d" "$tmp/seen"
    echo "\$*" >"$tmp/popup-args"
    cat "$tmp/say" >"\$d/answer" ;;
esac
EOF
printf '#!/bin/sh\nexit 0\n' >"$bin/notify-send"; chmod +x "$bin/"*
call() {  # call <tool> <json>
  env -u TMUX -u TMUX_PANE PATH="$bin:$PATH" XDG_STATE_HOME="$tmp/state" XDG_CACHE_HOME="$tmp/cache" XDG_CONFIG_HOME="$tmp/conf" "$here/bin/sangam" call "$1" "$2" 2>&1
}
seen() { grep -qF "$1" "$tmp/seen/$2" || fail "$2 lacks: $1"; }

echo no >"$tmp/say"
out=$(call pr_merge '{"pr":"acme/shop#9","auto":true,"delete_branch":true,"why":"get it merged"}')
grep -q "declined" <<<"$out" || fail "a no is not reported as declined: $out"
[ ! -e "$tmp/gh-writes" ] || fail "merged after a no"
grep -q -- " -B " "$tmp/popup-args" || fail "the popup keeps tmux's border"
# every label and every detail row shows, the last one too (no newline at its end)
request last; printf 'bad\tfirst label\nplain\tlast label' >"$tmp/last/chips"; printf 'H\tThe merge\nF\tFrom\tx\nF\tAs\tlast-row' >"$tmp/last/facts"
open last 150 40; s=$(screen)
for want in "first label" "last label" "last-row"; do grep -qF "$want" <<<"$s" || fail "missing the $want"; done
# the countdown stays clear of the border
grep -q "is a no│" <<<"$s" && fail "the countdown runs into the border"
seen "Auto-merge" kind; seen danger tone; seen "merge into" say; seen main target; seen "Turn on auto-merge" action
seen "not ready: 1 check failed" chips; seen "merges later" chips; seen "lands on main" chips; seen "deletes the branch" chips; seen "moves 1 stacked PR" chips
seen "Not ready yet" facts; seen "✗"$'\t'"Checks: 1 failed" facts; seen "○"$'\t'"Review: needs an approval" facts; seen "fix/search" facts
seen "a1f3c09" frame; seen "✗ e2e / results" frame; seen "failed 6 minutes ago · l opens the log" frame; seen "Waiting for a review from arjun" frame
seen "What happens if you approve" frame; seen "When the check passes and arjun approves, GitHub merges it into main" frame; seen "Method"$'\t'"squash, 1 commit into 1" facts; seen "https://example.com/log" log; seen "https://example.com/pr/9" url; seen "diff --git" diff

echo yes >"$tmp/say"
out=$(call pr_merge '{"pr":"acme/shop#9","method":"rebase"}')
grep -q "Merged" <<<"$out" || fail "merge: $out"; grep -q -- "--rebase" "$tmp/gh-writes" || fail "not a rebase"
seen "rebase and merge into" say; seen "Merge into main" action
seen "1. main gets 1 new commit" frame; seen "2. #10 retargets to main" frame; seen "Review: needs an approval" facts

out=$(call pr_comment '{"pr":"acme/shop#9","body":"Looks good @dana-r"}')
grep -q "Posted" <<<"$out" || fail "comment: $out"
seen Comment kind; seen "Post the comment" action; seen "public on the PR" chips; seen "Looks good" text; seen "Fix search" facts
seen "Who gets notified" facts; seen "P"$'\t'"priya"$'\t'"author" facts; seen "P"$'\t'"arjun"$'\t'"reviewer" facts; seen "P"$'\t'"dana-r"$'\t'"mentioned" facts
seen "notifies 3 people" chips; grep -qP '^P\tsam\t' "$tmp/seen/facts" && fail "you are on the notified list"
# and on screen: the people, and the text as GitHub shows it
printf 'Claude Code' >"$tmp/seen/who"; printf '## Heading\nsee `x.go` @dana-r\n' >"$tmp/seen/text"; cp "$tmp/seen/text" "$tmp/seen/orig"; date +%s >"$tmp/seen/since"; rm -f "$tmp/seen/answer"
stop; t new -d -s o -x 150 -y 40 "env -u TMUX SANGAM_ASK='$tmp/seen' bash '$here/bin/sangam' --approve-ui; sleep 30"; drawn; s=$(screen)
for want in "wants to comment as sam" "· priya author" "· dana-r mentioned" "Edit first" "j/k scroll" "see x.go @dana-r"; do grep -qF "$want" <<<"$s" || fail "comment screen: missing $want"; done
grep -qF "## Heading" <<<"$s" && fail "comment screen: shows the heading's #"

out=$(call pr_review '{"pr":"acme/shop#9","event":"request_changes","body":"Please fix"}')
grep -q "Review submitted" <<<"$out" || fail "review: $out"
seen "request changes" target; seen " as sam" after; seen "blocks the merge" chips; seen "notifies priya" chips; seen "diff --git" diff
seen "This review" facts; seen "Request changes" facts; seen "Replaces your earlier approval" facts

# Answered on the phone (ekatva writes the answer, and the method when it changed it):
# the popup says so and closes.
ph=$tmp/phone; mkdir -p "$ph"; printf 'Claude Code' >"$ph/who"; printf 'merge (merge) acme/shop#7' >"$ph/what"
printf 'Fix the thing\nfix/x → main · open\nmergeable: mergeable (clean) · review: approved · checks: pass\nas sam\n' >"$ph/details"; : >"$ph/why"; date +%s >"$ph/since"
stop; t new -d -s o -x 150 -y 40 "env -u TMUX SANGAM_RESULT_SECS=5 SANGAM_ASK='$ph' bash '$here/bin/sangam' --approve-ui; sleep 30"; sleep 1.2
mkdir "$ph/claimed"; printf 'squash\n' >"$ph/method"; printf 'yes\n' >"$ph/answer"; sleep 1.5; s=$(screen)
grep -qF "Approved on your phone" <<<"$s" || fail "phone answer: popup doesn't say so"
grep -qF "squashes and merges into main" <<<"$s" || fail "phone answer: doesn't say it squashes"
stop

# The phone has the claim (its answer being written): y in the popup changes nothing.
request race; stop
t new -d -s o -x 120 -y 30 "env -u TMUX SANGAM_RESULT_SECS=3 SANGAM_ASK='$tmp/race' bash '$here/bin/sangam' --approve-ui; sleep 30"; sleep 1.2
mkdir "$tmp/race/claimed"; t send-keys -t o y; sleep .3; printf 'no\n' >"$tmp/race/answer"; sleep 1.2
[ "$(cat "$tmp/race/answer")" = no ] || fail "race: the popup's y overwrote the phone's answer"
grep -qF "Declined on your phone" <<<"$(screen)" || fail "race: the popup doesn't say the phone answered"
stop

# Answered before the popup drew (the phone was quicker): it says so at once.
request before; mkdir "$tmp/before/claimed"; echo yes >"$tmp/before/answer"; stop
t new -d -s o -x 120 -y 30 "env -u TMUX SANGAM_RESULT_SECS=3 SANGAM_ASK='$tmp/before' bash '$here/bin/sangam' --approve-ui; sleep 30"; sleep 1.4
grep -qF "Approved on your phone" <<<"$(screen)" || fail "answered before it drew: popup still asks"
stop

# sangam is done with the request (the folder went, e.g. while the diff was open): it closes.
request gone; stop
t new -d -s o -x 120 -y 30 "env -u TMUX SANGAM_RESULT_SECS=3 SANGAM_ASK='$tmp/gone' bash '$here/bin/sangam' --approve-ui; sleep 30"; sleep 1.2
rm -rf "$tmp/gone"; sleep 1.5
grep -qF "Answered elsewhere" <<<"$(screen)" || fail "folder gone: the popup stays"
[ ! -e "$tmp/gone" ] || fail "folder gone: the popup made it again"
stop

[ "$fails" -eq 0 ] && echo "approve popup: ok"
exit "$fails"
