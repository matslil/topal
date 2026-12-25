use language (version is v0.1)

# TK-DEC-655. An inactive provider reports the entire application
# interval in address order. Construction slots may have any order.
identity? is fn (value : Int) -> Boolean
  (value > 0) and (value < 18446744073709551616)

owner? is fn ((life : Int, generation : Int, first : Int, provider : Int, construction : Int)) -> Boolean
  session is (identity? life) and ((identity? generation) and (identity? first))
  session and ((identity? provider) and (identity? construction))

frame-provider is fn ((life : Int, generation : Int, first : Int, provider : Int, construction : Int)) -> Int
  provider

aligned? is fn (value : Int, width : Int) -> Boolean
  width = 0
    true then false
    false then (value % width) = 0

domain? is fn ((width : Int, minimum : Int, ceiling : Int)) -> Boolean
  size is ((width >= 8) and (width <= 4611686018427387904)) and (aligned? (9223372036854775808, width))
  bounds is (minimum >= 0) and ((minimum < ceiling) and (identity? ceiling))
  (size and bounds) and ((aligned? (minimum, width)) and (aligned? (ceiling, width)))

inside? is fn ((width : Int, minimum : Int, ceiling : Int), (low : Int, high : Int)) -> Boolean
  bounded is (minimum <= low) and ((low < high) and (high <= ceiling))
  bounded and ((aligned? (low, width)) and (aligned? (high, width)))

pub exclusions is fn (
  guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean)
) -> List (Int, Int)
  pinned fold guards { ranges, (provider, grant, low, high, read, write, execute) } ranges append (low, high)

clear? is fn (guards : List (Int, Int), (low : Int, high : Int)) -> Boolean
  guards fold true { ok, (start, stop) } ok and ((stop <= low) or (high <= start))

# Each present row consumes one unique binding. The final count
# prevents a repeated expectation from hiding a missing page.
Walk is Union
  BadSpace
  Walking : (Int, List (Int, Int))

present is fn (
  (low : Int, high : Int, provider : Int, grant : Int),
  (width : Int, seen : List (Int, Int), guards : List (Int, Int), matched : Boolean)
) -> Walk
  named is (identity? provider) and (identity? grant)
  fresh is seen fold true { ok, pair } ok and (not (pair = (provider, grant)))
  exact is (high = (low + width)) and (clear? (guards, (low, high)))
  (named and fresh) and (matched and exact)
    false then BadSpace
    true then Walking (high, seen append (provider, grant))

absent is fn (
  (grant : Int, high : Int, read : Boolean, write : Boolean, execute : Boolean), seen : List (Int, Int)
) -> Walk
  (grant = 0) and (not (read or (write or execute)))
    false then BadSpace
    true then Walking (high, seen)

classify is fn (
  (provider : Int, grant : Int, low : Int, high : Int, read : Boolean, write : Boolean, execute : Boolean),
  (width : Int, seen : List (Int, Int), guards : List (Int, Int), wanted : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Walk
  row is (provider, grant, low, high, read, write, execute)
  provider = 0
    true then absent ((grant, high, read, write, execute), seen)
    false then present ((low, high, provider, grant), (width, seen, guards, wanted fold false { found, page } found or (page = row)))

ordered is fn (
  (next : Int, seen : List (Int, Int)),
  (width : Int, ceiling : Int, guards : List (Int, Int), wanted : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), row : (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Walk
  follows? (row, (next, width, ceiling))
    false then BadSpace
    true then classify (row, (width, seen, guards, wanted))

follows? is fn (
  (provider : Int, grant : Int, low : Int, high : Int, read : Boolean, write : Boolean, execute : Boolean),
  (next : Int, width : Int, ceiling : Int)
) -> Boolean
  span is (next = low) and ((low < high) and (high <= ceiling))
  (span and (aligned? (high, width))) and (not (write and execute))

advance is fn (
  cursor : Walk,
  input : (Int, Int, List (Int, Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean), (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Walk
  cursor
    BadSpace then BadSpace
    Walking fields then ordered (fields, input)

complete? is fn ((next : Int, seen : List (Int, Int)), (ceiling : Int, count : Int)) -> Boolean
  (next = ceiling) and ((entry-count seen) = count)

finished? is fn (cursor : Walk, end : (Int, Int)) -> Boolean
  cursor
    BadSpace then false
    Walking fields then complete? (fields, end)

walk? is fn (
  (width : Int, minimum : Int, ceiling : Int, guards : List (Int, Int)),
  (wanted : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), spans : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Boolean
  none : List (Int, Int) is Empty
  initial is Walking (minimum, none)
  final is spans fold initial { cursor, row } advance (cursor, (width, ceiling, guards, wanted, row))
  count : Int is entry-count wanted
  finished? (final, (ceiling, count))

# TK-DEC-660. The provider has not built an inactive space yet.
# Reject aliases across both sets without assuming an address order.
admit-page is fn (
  (valid : Boolean, taken : List (Int, Int), seen : List (Int, Int), domain : (Int, Int, Int)),
  (provider : Int, grant : Int, low : Int, high : Int, read : Boolean, write : Boolean, execute : Boolean)
) -> (Boolean, List (Int, Int), List (Int, Int))
  named is (identity? provider) and (identity? grant)
  fresh is seen fold true { ok, earlier } ok and (not (earlier = (provider, grant)))
  exact is one-page? (domain, (low, high))
  free is (clear? (taken, (low, high))) and (not (write and execute))
  allowed is (valid and named) and (fresh and (exact and free))
  (allowed, taken append (low, high), seen append (provider, grant))

one-page? is fn ((width : Int, minimum : Int, ceiling : Int), (low : Int, high : Int)) -> Boolean
  (high = (low + width)) and (inside? ((width, minimum, ceiling), (low, high)))

admitted? is fn ((valid : Boolean, taken : List (Int, Int), seen : List (Int, Int))) -> Boolean
  valid

valid-plan? is fn (
  plan : Record (owner : (Int, Int, Int, Int, Int), width : Int, minimum : Int, ceiling : Int, guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Boolean
  domain is (plan width, plan minimum, plan ceiling)
  valid is (plan guards) fold (domain? domain) { ok, guard } ok and (inside? (domain, guard))
  provider is frame-provider (plan owner)
  local is (plan targets) fold true { ok, (source, grant, low, high, read, write, execute) } ok and (source = provider)
  (owner? (plan owner)) and (valid and local)

pub proposed? is fn (
  plan : Record (owner : (Int, Int, Int, Int, Int), width : Int, minimum : Int, ceiling : Int, guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Boolean
  domain is (plan width, plan minimum, plan ceiling)
  wanted is (plan pinned) fold (plan targets) { pages, page } pages append page
  seen : List (Int, Int) is Empty
  (valid-plan? plan) and (not (empty? (plan targets)))
    false then false
    true then admitted? (wanted fold (true, plan guards, seen) { (ok, taken, prior), page } admit-page ((ok, taken, prior, domain), page))

pub verified-targets is fn (
  plan : Record (owner : (Int, Int, Int, Int, Int), width : Int, minimum : Int, ceiling : Int, guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean)),
  report : Record (owner : (Int, Int, Int, Int, Int), inactive : Boolean, spans : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> List (Int, Int, Int, Int, Boolean, Boolean, Boolean)
  empty : List (Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
  same is (report inactive) and ((plan owner) = (report owner))
  wanted is (plan pinned) fold (plan targets) { pages, page } pages append page
  checked is walk? ((plan width, plan minimum, plan ceiling, plan guards), (wanted, report spans))
  (same and (valid-plan? plan)) and checked
    false then empty
    true then plan targets
