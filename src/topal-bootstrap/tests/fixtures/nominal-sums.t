use language (version is v0.1)

Choice is Variant (Int, String, Int)
Flag is Union
  Off
  Enabled : Boolean
  Reason : String

describe is fn (item : Choice) -> String
  item
    Choice at 2 number then "last"
    Choice at 0 number then "first"
    Choice at 1 text then text

same is fn (left : Choice, right : Choice) -> Boolean
  left = right

first is Choice at 0 42
last is Choice at 2 42
middle is Choice at 1 "answer"
enabled is Enabled false
message is Reason "off"
(first, middle, last, describe first, describe middle, describe last,
 same (first, last), same (middle, middle), first != last,
 Off = Off, Off != enabled, enabled = (Enabled false),
 message = (Reason "off"), message != (Reason "on"))
