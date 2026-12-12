#!/usr/bin/env topal
use language (version is v0.1)
# TOPAL-COLLECTION-FOLD-001, TOPAL-TYPE-PRODUCT-001, TOPAL-COMPILER-SUM-001.
# Retain the first row with a score, including zero, and its original values.
Choice is Union
  Unset
  Selected : (Int, List Int, Optional Int)

choose is fn (row : (Int, List Int, Optional Int), score : Optional Int) -> Choice
  score
    None then Unset
    Some value then Selected row

visit is fn (previous : Choice, (id : Int, values : List Int, score : Optional Int)) -> Choice
  previous
    Unset then choose ((id, values, score), score)
    Selected row then previous

pick is fn (rows : List (Int, List Int, Optional Int)) -> Choice
  rows fold Unset { state, row } visit (state, row)

missing : Optional Int is None
zero : Optional Int is Some 0
values : List Int is Entry (-3, Entry (9, Empty))
empty : List (Int, List Int, Optional Int) is Empty
first is empty append (1, values, missing)
second is first append (2, values, zero)
all is second append (3, values append 7, Some 11)
last is all fold Unset { state, (id, items, score) } Selected (id, items, score)
(pick empty, pick first, pick second, pick all, last)
