#!/usr/bin/env topal
use language (version is v0.1)
# TOPAL-COLLECTION-FOLD-001. A rejected row discards the whole selection.
extend is fn ((values : List Int, target : Int, accepted : Boolean)) -> Optional List Int
  absent : Optional List Int is None
  accepted
    true then Some (values append target)
    false then absent

step is fn ((previous : Optional List Int, target : Int, data : List Int)) -> Optional List Int
  previous
    None then previous
    Some values then extend (values, target, empty? data)

select-targets is fn (rows : List (Int, Int, List Int)) -> Optional List Int
  empty : List Int is Empty
  rows fold (Some empty) { previous, (key, target, data) } step (previous, target, data)

empty : List (Int, Int, List Int) is Empty
none : List Int is Empty
one : List Int is Entry (7, Empty)
first-row is empty append (17, 44, none)
valid is (first-row append (3, 8, none)) append (17, 44, none)
invalid is (first-row append (3, 8, one)) append (17, 44, none)
(select-targets empty, select-targets valid, select-targets invalid)
