#!/usr/bin/env topal
use language (version is v0.1)
# A reading can carry a value with annotations or a reason for its absence.
present is fn (value : Optional (Int, Optional Int, Optional List Int)) -> Boolean
  value
    Some reading then true
    None then false

blank : List (Int, Optional String, Optional (Int, Optional Int, Optional List Int)) is Empty
no-error : Optional String is None
missing : Optional (Int, Optional Int, Optional List Int) is None
digits : List Int is Empty
annotation : Optional List Int is Some digits
scale : Optional Int is Some 0
reading is (3, no-error, Some (0, scale, annotation))
failure is (4, Some "missing", missing)
rows is (blank append reading) append failure
kept is rows select { (id, error, value) } present value
flags : List (Int, Optional Boolean, Optional String) is Empty
flag is (4, Some false, Some "missing")
((flags append flag) contains-entry flag, kept, rows)
