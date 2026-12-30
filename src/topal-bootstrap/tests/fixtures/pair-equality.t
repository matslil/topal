use language (version is v0.1)

Choice is Enum (Left, Right)
Message is Union
  Label : String
  Stop

make is fn (value : Int) -> (Int, String)
  (value, "value")

same-fields is fn ((value : Int, text : String)) -> Boolean
  (value, text) = (42, "value")

check is fn () -> Boolean
  (make 41) != (make 42)

enabled is (true, ())
first is (Left, Some "one")
second is (Label "a", Stop)
(check (), same-fields (make 42), enabled = (true, ()),
 first = (Right, Some "one"), first != (Left, None String),
 second = (Label "a", Stop), second = (Stop, Stop),
 ("same", "x") = ("same", "y"))
