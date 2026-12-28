use language (version is v0.1)

# TK-DEC-868. The first two event numbers identify a pair of histories.
# Supply both orders of the remaining events. 0 closes admission and
# 1, 2 and 3 select individual tickets on the chosen service or board.
# Retire one generation and observe it after every event.
retirement is fn (action : Int) -> String
  action
    = 0 then "retire 1 1"
    = 1 then "release 1 1 1 5"
    = 2 then "release 1 1 2 8"
    otherwise "release 1 1 3 5"

observe is fn (history : String, event : Int) -> String
  lf is "
"
  history concat lf concat (retirement event) concat lf concat "observe 42"

pub single is fn ((a : Int, b : Int, c : Int, d : Int)) -> String
  start is "publish 42 37
acquire 1 1 5
acquire 1 1 8
acquire 1 1 5"
  half is observe (observe (start, a), b)
  history is observe (observe (half, c), d)
  history concat "
publish 42 74"

# Close the board with three tickets on two services. After closure
# ask for the outstanding count after every remaining release.
board-event is fn (event : Int) -> String
  event
    = 0 then "shutdown"
    = 1 then "release 1 1 1 5"
    = 2 then "release 1 1 2 5"
    otherwise "release 2 1 3 9"

shutdown is fn ((history : String, stopped : Boolean), event : Int) -> (String, Boolean)
  lf is "
"
  more is history concat lf concat (board-event event)
  stopped
    true then (more concat lf concat "shutdown", true)
    false then (more, event = 0)

finish is fn ((history : String, stopped : Boolean)) -> String
  history concat "
publish 42 74"

pub board is fn ((a : Int, b : Int, c : Int, d : Int)) -> String
  start is "publish 42 17
publish 43 23
acquire 1 1 5
acquire 1 1 5
acquire 2 1 9"
  half is shutdown (shutdown ((start, false), a), b)
  finish (shutdown (shutdown (half, c), d))
