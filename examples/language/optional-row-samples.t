#!/usr/bin/env topal
use language (version is v0.1)
# A missing sample differs from a sample with no measurements.
sample is fn (id : Int, values : List Int) -> Optional (Int, Int, List Int)
  count : Int is entry-count values
  Some (id, count, values)

contents is fn ((id : Int, count : Int, values : List Int)) -> List Int
  values

measurements is fn (item : Optional (Int, Int, List Int)) -> Optional List Int
  absent : Optional List Int is None
  item
    None then absent
    Some row then Some (contents row)

numbered is fn (values : List Nat) -> Optional (Int, Int, List Nat)
  Some (8, 1, values)

missing : Optional (Int, Int, List Int) is None
empty : List Int is Empty
data is (empty append (-2)) append 18446744073709551616
observed is sample (7, data)
blank is sample (9, empty)
none : List Nat is Empty
rows : List (Int, Optional (Int, Int, List Int)) is Empty
samples is (rows append (3, observed)) append (4, missing)
(observed, measurements observed, measurements blank, measurements missing, first samples, numbered (none append (Nat 5)))
