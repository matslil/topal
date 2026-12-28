use language (version is v0.1)
use library drivers (version is v0.1)

# TK-DRIVER-ACQUISITION-001. Each call starts a separate attempt.
# Keep the final line feed, including for the empty history.
replay is drivers acquisitions solve
lf is "
"
line : Function is { text } text concat lf
check : Function is { history } replay (line history)
after : Function is { history, event } (line history) concat event

# Plan in request order. Tickets do not sort into acquisition order.
plan is "request 8 1
request 2 4
request 8 1
request 0 0
begin"
one is after (plan, "acquired 8 1 23")
two is after (one, "acquired 2 4 17")
three is after (two, "acquired 8 1 9")
four is after (three, "acquired 0 0 11")

# Check each prefix, transfer attempt, failure and release prefix.
finish : Function is { prefix } check (after (prefix, "succeeded"))
undo : Function is { prefix } after (prefix, "failed")
last is "released 8 1 23"
last-two is after ("released 2 4 17", last)
first-of-three is "released 8 1 9"
first-of-four is "released 0 0 11"
drop-four is after (undo four, first-of-four)
drop-three is after (drop-four, first-of-three)
drop-two is after (drop-three, "released 2 4 17")
partial is after (undo three, first-of-three)
prefixes is (
  check plan, finish plan, check (undo plan),
  check one, finish one, check (undo one), check (after (undo one, last)),
  check two, finish two, check (undo two),
  check (after (undo two, "released 2 4 17")), check (after (undo two, last-two)),
  check three, finish three, check (undo three), check partial,
  check (after (partial, "released 2 4 17")), check (after (partial, last-two)),
  check four, finish four, check (undo four), check drop-four, check drop-three,
  check drop-two, check (after (drop-two, last))
)

empty-plan is (
  check "", finish "begin", check (undo "begin"), check (after ("begin", "acquired 0 0 0"))
)

# The first refusal must survive the trailing failure and release.
requests is "request 2 3
request 9 4"
waiting is after (requests, "begin
acquired 2 3 6")
suffix is "failed
released 2 3 6"
unexpected : Function is { event } check (after (after (waiting, event), suffix))
acquisition is (
  check (after (requests, "request 2 4
begin")),
  unexpected "acquired 9 3 1", unexpected "acquired 2 4 1",
  unexpected "acquired 9 4 6", unexpected "acquired 9 4 -1",
  unexpected "acquired 9 -1 7", unexpected "acquired -1 4 7",
  unexpected "begin", unexpected "request 9 4", unexpected "released 2 3 6"
)

held is "request 4 2
request 4 2
begin
acquired 4 2 3
acquired 4 2 7
failed"
during : Function is { event } check (after (held, event))
reversal is (
  during "released 4 2 3", during "released 4 2 5", during "released 4 1 7", during "released 9 2 7",
  during "failed", during "succeeded", during "request 1 1", during "acquired 1 1 1", during "begin",
  during "released 4 2 7
released 4 2 7"
)

setup is "request 1 2
begin
acquired 1 2 0"
closed : Function is { ending, event } check (after (after (setup, ending), event))
rollback is "failed
released 1 2 0"
terminal is (
  closed (rollback, "begin"), closed (rollback, "request 1 2"), closed (rollback, "acquired 1 2 0"),
  closed (rollback, "failed"), closed (rollback, "succeeded"), closed (rollback, "released 1 2 0"),
  closed ("succeeded", "begin"), closed ("succeeded", "request 1 2"), closed ("succeeded", "acquired 1 2 0"),
  closed ("succeeded", "failed"), closed ("succeeded", "succeeded"), closed ("succeeded", "released 1 2 0")
)

bad-input is (
  check "request -1 2", check "request 1 -2",
  check "acquired 1 2 3", check "succeeded", check "failed", check "released 1 2 3",
  check "unknown", check "request", check "request 3", check "request 1 z 2",
  check "begin 0 0", check "acquired 1 2", check "acquired 1 2 3 4", check "released 1 2 none"
)

(prefixes, empty-plan, acquisition, reversal, terminal, bad-input)
