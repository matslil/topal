use language (version is v0.1)

initial is fn (n : Int) -> Int
  n + 1

next is fn (n : Int) -> Int
  n + 1

next is fn (s : String) -> String
  s concat "!"

read is fn (space : Scope) -> Int
  space answer

pass is fn (space : Scope) -> Int
  read space

relay is fn (space : Scope) -> Int
  pass space

call-next is fn (space : Scope) -> String
  space next "Topal"

unused is Completed
answer is initial 41
saved : Scope is root
extra is "text"
(relay saved, read root, call-next saved)
