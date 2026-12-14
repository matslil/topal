use language (version is v0.1)

# TK-LINUX-EXEC-INPUT-001. This is the ordinary MMU path. The earlier
# static copy profile has independent vector bounds and error order.
pub InputSpace is Union
  UnreportedSpace
  InaccessibleString
  ExcessStrings
  StringSpace : (Int, Int)

quotient is fn ((whole : Int, remainder : Int)) -> Int
  whole

# The floor and ceiling are Linux byte limits. The per-string limit
# scales with the target page size independently of this calculation.
cap is fn (quarter : Int) -> Int
  quarter > 6291456
    true then 6291456
    false then quarter

allowance is fn (soft : Int) -> Int
  capped is cap (quotient (soft /% 4))
  capped < 131072
    true then 131072
    false then capped

charged-count is fn (argc : Int) -> Int
  argc = 0
    true then 1
    false then argc

pointer-charge is fn (
  (width : Int, page : Int, soft : Int, position : Int),
  (argc : Int, envc : Int)
) -> InputSpace
  cost is ((charged-count argc) + envc) * width
  space is (allowance soft) - cost
  excess is (argc > 2147483647) or (envc > 2147483647)
  excess or ((space <= 0) or (position < space))
    true then ExcessStrings
    false then StringSpace (space, page * 32)

unsigned? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

pub input-budget is fn (
  (width : Int, page : Int, soft : Int, position : Int),
  (argc : Int, envc : Int)
) -> InputSpace
  dimensions is (width > 0) and (page > 0)
  observations is (unsigned? soft) and (unsigned? position)
  counts is (argc >= 0) and (envc >= 0)
  dimensions and (observations and counts)
    false then UnreportedSpace
    true then pointer-charge ((width, page, soft, position), (argc, envc))

subtract-string is fn ((space : Int, maximum : Int, length : Int), terminated : Boolean) -> InputSpace
  terminated
    false then InaccessibleString
    true then charge-terminated ((space, maximum), length)

charge-terminated is fn ((space : Int, maximum : Int), length : Int) -> InputSpace
  length > space
    true then ExcessStrings
    false then StringSpace (space - length, maximum)

observe-end is fn ((space : Int, maximum : Int, length : Int), ending : Optional Boolean) -> InputSpace
  ending
    None then UnreportedSpace
    Some terminated then subtract-string ((space, maximum, length), terminated)

# A complete nonzero prefix at the per-string ceiling establishes
# excess without a further read. Otherwise termination comes first.
check-length is fn ((space : Int, maximum : Int), (prefix : Int, ending : Optional Boolean)) -> InputSpace
  prefix >= maximum
    true then ExcessStrings
    false then observe-end ((space, maximum, prefix + 1), ending)

pub charge-string is fn (budget : InputSpace, (prefix : Int, ending : Optional Boolean)) -> InputSpace
  budget
    StringSpace limits then checked-charge (limits, (prefix, ending))
    otherwise budget

checked-charge is fn ((space : Int, maximum : Int), (prefix : Int, ending : Optional Boolean)) -> InputSpace
  (prefix < 0) or ((space < 0) or (maximum <= 0))
    true then UnreportedSpace
    false then check-length ((space, maximum), (prefix, ending))
