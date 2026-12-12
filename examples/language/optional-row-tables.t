#!/usr/bin/env topal
use language (version is v0.1)
# Preserve ordered readings and report the last completed group.
record is fn (before : Optional List (Int, Int, Int), id : Int) -> Optional List (Int, Int, Int)
  missing : Optional List (Int, Int, Int) is None
  before
    None then missing
    Some rows then Some (rows append (id, id + 1, id + 2))

last is fn (rows : List (Int, Int, Int)) -> Optional Int
  missing : Optional Int is None
  rows fold missing { previous, (a, b, c) } Some c

groups is fn (ids : List Int) -> Optional List (Int, Int, Int)
  initial : List (Int, Int, Int) is Empty
  ids fold (Some initial) { previous, id } record (previous, id)

empty : List Int is Empty
ids is (empty append 2) append 7
missing : Optional List (Int, Int, Int) is None
blank : List (Int, Optional List (Int, Int, Int)) is Empty
rows is ((blank append (0, missing)) append (1, groups empty)) append (2, groups ids)
finish is fn (value : Optional List (Int, Int, Int)) -> Optional Int
  absent : Optional Int is None
  value
    None then absent
    Some data then last data

(rows, first rows, finish (groups empty), finish (groups ids))
