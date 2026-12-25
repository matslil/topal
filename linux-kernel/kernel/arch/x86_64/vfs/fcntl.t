use language (version is v0.1)

# TK-X64-FCNTL-001. The three arguments are unsigned register images.
register? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

minimum is fn (low : Int) -> Int
  low < 2147483648
    true then low
    false then low - 4294967296

duplicate-request is fn (command : Int, low : Int) -> Optional (Int, Boolean)
  absent : Optional (Int, Boolean) is None
  command
    = 0 then Some (minimum low, false)
    = 1030 then Some (minimum low, true)
    otherwise absent

flag-request is fn (command : Int, low : Int) -> Optional Boolean
  absent : Optional Boolean is None
  command = 2
    true then Some ((low % 2) = 1)
    false then absent

pub decode-fcntl is fn ((descriptor : Int, command : Int, argument : Int)) -> Record (descriptor : Optional Int, read-flag : Boolean, write-flag : Optional Boolean, read-status : Boolean, duplicate : Optional (Int, Boolean), capacity : Boolean)
  missing : Optional Int is None
  no-change : Optional Boolean is None
  no-alias : Optional (Int, Boolean) is None
  fd is descriptor % 4294967296
  cmd is command % 4294967296
  low is argument % 4294967296
  ((register? descriptor) and (register? command)) and (register? argument)
    false then (descriptor is missing, read-flag is false, write-flag is no-change, read-status is false, duplicate is no-alias, capacity is false)
    true then (descriptor is Some fd, read-flag is (cmd = 1), write-flag is flag-request (cmd, low), read-status is (cmd = 3), duplicate is duplicate-request (cmd, low), capacity is (cmd = 1032))
