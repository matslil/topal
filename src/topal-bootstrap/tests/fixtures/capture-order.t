use language (version is v0.1)

retain is fn (operation : Function) -> Function
  operation

make-text is fn (z : String, a : String) -> Function
  combine : Function is { base } base concat z concat a
  retain combine

make-pair is fn (z : Int, a : Completed) -> Function
  { unused } (z, a)

first is make-text ("abc", "def")
other is make-text ("1", "2")
pair is make-pair (42, Completed)
(first "-", other "0", first "+", pair 0)
