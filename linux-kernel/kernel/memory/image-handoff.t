use language (version is v0.1)
use library memory (version is v0.1)
use library policy (version is v0.1)

# TK-DEC-646, TK-DEC-654, TK-DEC-655. The owner and geometry are
# independent of the provider's report. Derive both comparisons
# from this single reservation, even when the report agrees with
# itself about an earlier generation or a different permission.
reservation is fn (
  (life : Int, generation : Int, first : Int, provider : Int, construction : Int),
  (width : Int, files : Int, stack : Int)
) -> (Int, Int, Int, Int, Int, Int)
  (life, generation, first, provider, width, files + stack)

storage is fn (
  (life : Int, generation : Int, first : Int, provider : Int, construction : Int), files : Int
) -> (Int, Int, Int, Int)
  (life, generation, first, files)

refused is fn () -> Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean), owner : Optional (Int, Int, Int, Int, Int))
  records : List List Int is Empty
  runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
  missing : Optional (Int, Int, Int, Int, Int) is None
  (records is records, runs is runs, owner is missing)

# TK-DEC-656. Forward the identity only with a complete comparison.
compare-access is fn (
  (owner : (Int, Int, Int, Int, Int), files : Int, width : Int, stack : Int, access : List (Int, Int, Boolean, Boolean, Boolean)),
  checked : Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean), owner : Optional (Int, Int, Int, Int, Int))
  key is storage (owner, files)
  policy elf-loads image-backed? ((key, width, stack), (access, checked runs))
    false then refused ()
    true then (records is checked records, runs is checked runs, owner is Some owner)

check-inventory is fn (
  plan : Record (owner : (Int, Int, Int, Int, Int), width : Int, minimum : Int, ceiling : Int, guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), files : Int, stack : Int, access : List (Int, Int, Boolean, Boolean, Boolean)),
  (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), pages : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean), owner : Optional (Int, Int, Int, Int, Int))
  held is reservation (plan owner, (plan width, plan files, plan stack))
  count is (plan files) + (plan stack)
  complete is ((plan files) > 0) and (((plan stack) > 0) and ((entry-count pages) = count))
  complete
    false then refused ()
    true then compare-access ((plan owner, plan files, plan width, plan stack, plan access), memory image-frames checked-handoff (held, (rows, pages)))

# TK-DEC-660. The exclusive provider still owes a separate walk.
same-owner? is fn (held : Optional (Int, Int, Int, Int, Int), expected : (Int, Int, Int, Int, Int)) -> Boolean
  held
    None then false
    Some key then key = expected

pub construction-request is fn (
  plan : Record (owner : (Int, Int, Int, Int, Int), width : Int, minimum : Int, ceiling : Int, guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), files : Int, stack : Int, access : List (Int, Int, Boolean, Boolean, Boolean)),
  inventory : Record (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Record (owner : Optional (Int, Int, Int, Int, Int), domain : (Int, Int, Int), guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  shape is (owner is plan owner, width is plan width, minimum is plan minimum, ceiling is plan ceiling, guards is plan guards, pinned is plan pinned, targets is inventory targets)
  checked is check-inventory (plan, (inventory rows, inventory targets))
  domain is (plan width, plan minimum, plan ceiling)
  missing : Optional (Int, Int, Int, Int, Int) is None
  empty : List (Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
  none : List (Int, Int) is Empty
  (memory image-space proposed? shape) and (same-owner? (checked owner, plan owner))
    false then (owner is missing, domain is (0, 0, 0), guards is none, pinned is empty, targets is empty)
    true then (owner is checked owner, domain is domain, guards is plan guards, pinned is plan pinned, targets is inventory targets)

pub checked-image is fn (
  plan : Record (owner : (Int, Int, Int, Int, Int), width : Int, minimum : Int, ceiling : Int, guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), files : Int, stack : Int, access : List (Int, Int, Boolean, Boolean, Boolean)),
  report : Record (owner : (Int, Int, Int, Int, Int), inactive : Boolean, spans : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int))
) -> Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean), owner : Optional (Int, Int, Int, Int, Int))
  expected is (owner is plan owner, width is plan width, minimum is plan minimum, ceiling is plan ceiling, guards is plan guards, pinned is plan pinned, targets is report targets)
  walk is (owner is report owner, inactive is report inactive, spans is report spans)
  pages is memory image-space verified-targets (expected, walk)
  check-inventory (plan, (report rows, pages))
