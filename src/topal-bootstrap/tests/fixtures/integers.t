use language (version is v0.1)
pick is fn (left : Int, right : Int) -> Int
  left = -0
    true then right
    false then left

same is fn ((first : Int, second : Int)) -> Boolean
  first = second

result is fn (value : Int) -> Int
  correct is same (value, -123456789012345678901234567890)
  matches is correct and (("ok" != "") and (true = true))
  matches
    true then value
    otherwise 0

number is 0 pick -123_456_789_012_345_678_901_234_567_890
result number
