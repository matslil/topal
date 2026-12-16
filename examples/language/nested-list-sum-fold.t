#!/usr/bin/env topal
use language (version is v0.1)
# TOPAL-COLLECTION-FOLD-001, TOPAL-COMPILER-SUM-001.
# Retain the concatenated prefix up to the first empty row.
Prefix is Union
  Collecting : List Int
  Stopped : List Int

extend is fn (values : List Int, row : List Int) -> Prefix
  empty? row
    true then Stopped values
    false then Collecting (values concat row)

step is fn (state : Prefix, row : List Int) -> Prefix
  state
    Collecting values then extend (values, row)
    Stopped values then state

prefix is fn (rows : List List Int) -> Prefix
  blank : List Int is Empty
  rows fold (Collecting blank) { state, row } step (state, row)

none : List List Int is Empty
empty : List Int is Empty
first-row : List Int is Entry (-3, Entry (0, Empty))
second-row : List Int is Entry (7, Empty)
rows is (none append first-row) append second-row
summary is rows fold (0, empty) { (count, values), row } (count + 1, values concat row)

# The entry classifier comes from the source even with another list level.
LastGroup is Union
  NoGroup
  Group : List List Nat

row : List Nat is Entry (7, Empty)
group : List List Nat is Entry (row, Empty)
groups : List List List Nat is Entry (group, Empty)
latest is groups fold NoGroup { previous, current } Group current
(
  prefix none,
  prefix rows,
  prefix ((rows append empty) append first-row),
  prefix (none append empty),
  summary,
  groups,
  latest
)
