use language (version is v0.1)

names is fn () -> List String
  Entry ("Ada", Empty)

flag is fn () -> Boolean
  true

retain is fn (item : Record (z : List String, a : Boolean, aa : Optional Int)) -> Record (aa : Optional Int, z : List String, a : Boolean)
  item

is-active is fn (item : Record (a : Boolean, aa : Optional Int, z : List String)) -> Boolean
  item a

original is retain (z is names (), aa is Some 42, a is flag ())
selected is is-active original
updated is original with (a is not selected)
retain updated
