# Layout changes only outside the parameter and argument lists.
use language (version is v0.1)
different is fn ((
    first : Boolean,
    second : Boolean
)) -> Boolean
    first xor second

flip is fn (value : Boolean) -> Boolean
   value
         false then true
 # Neither this line nor a blank line changes the rule level.

         true then false

label is fn (choice : Boolean) -> String
 choice
   true then "enabled"
   otherwise "disabled"

active is fn (source : String) -> Boolean
    source
      = "yes" then true
      otherwise false

solve is fn (source : String) -> String
    choice is active source
    changed is different (
       choice,
 false)
    label ((not (flip changed))
     and (choice or false))
