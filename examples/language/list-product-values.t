#!/usr/bin/env topal
use language (version is v0.1)
# A row has an identity, a name, an optional score and a selection flag.
# Preserve a known zero score when filtering and keep the original rows.
after-head is fn (rows : List (Int, String, Optional Int, Boolean)) -> List (Int, String, Optional Int, Boolean)
  rows
    Empty then rows
    Entry (head, rest) then rest

absent : Optional Int is None
empty : List (Int, String, Optional Int, Boolean) is Empty
start is empty append (1, "one", absent, true)
middle is start append (2, "two", Some 1, false)
rows is middle append (3, "three", Some 0, true)
kept is rows select { (id, name, score, include) } include
totals is kept fold (0, 0) { (count, sum), (id, name, score, include) } (count + 1, sum + id)
# Fold the selected identifiers in order. With no entries the seed survives.
digits is kept fold 0 { value, (id, name, score, include) } (value * 10) + id
seed is empty fold -1 { value, (id, name, score, include) } value + id
no-row : Optional (Int, String, Optional Int, Boolean) is None
last is kept fold no-row { previous, row } Some row
(
  first empty, first kept, last, totals, entry-count rows, entry-count kept,
  kept contains-entry (3, "three", Some 0, true),
  kept contains-entry (3, "three", absent, true),
  after-head kept, start, digits, seed
)
