use language (version is v0.1)

# Synthetic ext4 provider for the mounted and Q35 delivery comparisons.
# Only this fixture substitutes for a production module.
pub RootCollection is Union
  Silent
  Fetching : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  Offered : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  Withheld : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  Answer : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))

pub fixed is fn (
  reply : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RootCollection
  Answer reply

pub stage is fn (
  piece : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), accept : Boolean
) -> RootCollection
  accept
    true then Offered piece
    false then Withheld piece

answer is fn (
  collection : RootCollection, missing : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  collection
    Answer reply then reply
    otherwise missing

selected? is fn (
  (mount : Int, source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Boolean
  source
    None then false
    Some selection then (mount = 3) and (selection = ((7, 3, 1048576, 2097152, 512, 512), 5, 10, 4096))

pub root-collection-reply is fn (
  collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  no-origin : Optional (Int, Int, Int) is None
  no-piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  selected? current
    true then answer (collection, (no-origin, no-piece, no-window))
    false then (no-origin, no-piece, no-window)

pub RootRead is Union
  Cursor : RootCollection

pub root-collection-read is fn (
  collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootRead
  selected? current
    true then Cursor collection
    false then Cursor Silent

contents is fn (read : RootRead) -> RootCollection
  read
    Cursor collection then collection

active is fn (read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))) -> RootCollection
  selected? current
    true then contents read
    false then Silent

pub root-read-piece is fn (
  read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  active (read, current)
    Offered piece then Some piece
    Withheld piece then Some piece
    otherwise absent

pub root-read-collect is fn (
  (read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  report : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RootCollection
  active (read, current)
    Offered piece then Answer report
    otherwise Silent

# After a confirmed prefix this double needs one more byte, at ticket 7.
remainder is fn (
  (key : Optional (Int, Int, Int), confirmed : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  remaining

pending is fn (collection : RootCollection) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  missing : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  collection
    Answer fields then remainder fields
    Fetching fields then Some fields
    otherwise missing

pub root-collection-request is fn (
  collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  pending (active (Cursor collection, current))
    None then absent
    Some window then Some ((7, 3, 1048576, 2097152, 512, 512), (7, 2048, 1, 4096))

answer-byte is fn (
  (view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, count : Int),
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, at : Int, size : Int, data : List Int)
) -> RootCollection
  matches is (region = (7, 3, 1048576, 2097152, 512, 512)) and ((ticket, at, size) = (7, 2048, 1))
  expected : List Int is Entry (98, Empty)
  matches and (((offset = 1) and (count = 1)) and (data = expected))
    false then Silent
    true then Offered (view, offset, data)

apply-report is fn (
  window : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootCollection
  report waiting
    true then wait-for-byte (window, report delivered)
    false then finish-byte (window, report delivered)

wait-for-byte is fn (
  window : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
  supplied : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootCollection
  supplied
    None then Fetching window
    Some fields then Silent

finish-byte is fn (
  window : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
  supplied : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootCollection
  supplied
    None then Silent
    Some fields then answer-byte (window, fields)

pub root-collection-return is fn (
  (collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootCollection
  pending (active (Cursor collection, current))
    None then Silent
    Some window then apply-report (window, report)
