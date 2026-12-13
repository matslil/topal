#!/usr/bin/env topal
use language (version is v0.1)
# A sample can have no coordinates. A missing sample has no row at all.
reading is fn (id : Int, point : Optional (Int, Int, Int)) -> Optional (Int, Optional (Int, Int, Int))
  Some (id, point)

coordinates is fn ((id : Int, point : Optional (Int, Int, Int))) -> Optional (Int, Int, Int)
  point

project is fn (sample : Optional (Int, Optional (Int, Int, Int))) -> Optional (Int, Int, Int)
  no-point : Optional (Int, Int, Int) is None
  sample
    None then no-point
    Some row then coordinates row

here : Optional (Int, Int, Int) is Some (-2, 0, 18446744073709551616)
missing : Optional (Int, Int, Int) is None
absent : Optional (Int, Optional (Int, Int, Int)) is None
first-sample is reading (3, here)
later is reading (4, missing)
empty : List (Int, Optional (Int, Int, Int)) is Empty
rows is empty append (3, here) append (4, missing)
(first-sample, later, absent, project first-sample, project later, project absent, first rows)
