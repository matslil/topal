#!/usr/bin/env topal
use language (version is v0.1)
# Preserve a nested result and the index built from its rows.
index-row is fn ((previous : Optional List (Int, Int), id : Int, count : Int)) -> Optional List (Int, Int)
  previous
    None then previous
    Some rows then Some (rows append (id, count))

report is fn (items : List (Int, (Optional (Int, String), List (Int, Int, List Int)))) -> Optional (Optional List (Int, Int), List (Int, (Optional (Int, String), List (Int, Int, List Int))))
  empty : List (Int, Int) is Empty
  index is items fold (Some empty) { previous, (id, (error, rows)) } index-row (previous, id, entry-count rows)
  Some (index, items)

no-error : Optional (Int, String) is None
measurements : List (Int, Int, List Int) is Empty
values : List Int is Entry (7, Empty)
good is (no-error, measurements append (1, 2, values))
bad is (Some (3, "missing"), measurements)
empty : List (Int, (Optional (Int, String), List (Int, Int, List Int))) is Empty
items is (empty append (5, good)) append (8, bad)
again : List Int is Entry (7, Empty)
other : List Int is Entry (8, Empty)
none : List Int is Empty
matching is measurements append (1, 2, again)
different is measurements append (1, 2, other)
shorter is measurements append (1, 2, none)
longer is matching append (1, 2, values)
observations is (
  items contains-entry (5, (no-error, matching)),
  items contains-entry (5, (no-error, different)),
  items contains-entry (5, (no-error, shorter)),
  items contains-entry (5, (no-error, longer)),
  items contains-entry (8, (Some (3, "missing"), measurements))
)
(report empty, report items, first items, observations)
