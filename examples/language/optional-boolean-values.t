#!/usr/bin/env topal
use language (version is v0.1)
# A missing observation differs from either Boolean result.
observation is fn (available : Boolean, value : Boolean) -> Optional Boolean
  available
    true then Some value
    false then None Boolean

label is fn (enabled : Boolean) -> String
  enabled
    true then "enabled"
    false then "disabled"

describe is fn (reading : Optional Boolean) -> String
  reading
    None then "unknown"
    Some enabled then label enabled

missing : Optional Boolean is None
yes is observation (true, true)
no is observation (true, false)
absent is observation (false, true)
(
  yes, no, absent,
  describe yes, describe no, describe absent,
  yes = (Some true), no = (Some false), absent = missing,
  yes != no, no != missing, missing != yes
)
