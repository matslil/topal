#!/usr/bin/env topal
use language (version is v0.1)
# Keep an absent report distinct from a report with empty tables.
report is fn (id : Int, (edges : List (Int, Int), rows : List (Int, Int, List Int), labels : List (Int, List Int, List Int))) -> Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int))
  missing : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)) is None
  id < 0
    true then missing
    false then Some (id, edges, rows, labels)

tables is fn (key : Int) -> (List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int))
  edges : List (Int, Int) is Empty
  rows : List (Int, Int, List Int) is Empty
  labels : List (Int, List Int, List Int) is Empty
  name : List Int is Entry (7, Empty)
  value : List Int is Empty
  key = 0
    true then (edges, rows, labels)
    false then (edges append (key, 1), rows append (key, -1, name), labels append (key, name, value))

count-rows is fn ((id : Int, edges : List (Int, Int), rows : List (Int, Int, List Int), labels : List (Int, List Int, List Int))) -> Int
  entry-count rows

size is fn (r : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int))) -> Int
  r
    None then -1
    Some data then count-rows data

absent is report (-1, tables 0)
blank is report (0, tables 0)
full is report (3, tables 7)
(absent, blank, full, size absent, size blank, size full)
