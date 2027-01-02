use language (version is v0.1)

retain is fn (value : (List Boolean, Boolean)) -> (List Boolean, Boolean)
  value

choose is fn (items : List Boolean, fallback : Boolean) -> Boolean
  items
    Empty then fallback
    Entry (first, rest) then first

carry is fn (value : (Optional Boolean, List String)) -> (Optional Boolean, List String)
  value

restore is fn (entry : Optional (Int, List Int)) -> (Int, List Int)
  entry
    Some pair then pair
    None then (0, Empty Int)

apply : Function is { (items, fallback) } choose (items, fallback)
flags : List Boolean is Entry (true, Empty)
pair is retain (flags, false)
names : List String is Entry ("Ada", Empty)
entry is Some (1, one 2)
(apply pair, carry (Some true, names), restore (uncons (one 3)), restore entry)
