use language (version is v0.1)
flip is fn (value : Boolean) -> Boolean
  not value

a is flip true
b is not (false or a)
b xor (a and true)
