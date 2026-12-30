use language (version is v0.1)

Envelope is Union
  Label : String
  Absent
  Coordinates : ((Int, Boolean), (String, Int))
  Amount : Int

Position is Variant ((Int, (String, Int)), String, (Int, (String, Int)))

position is fn (item : Position) -> (Int, (String, Int))
  item
    Position at 0 value then value
    Position at 1 text then (0, (text, 0))
    Position at 2 value then value

combine is fn (left : (Int, Boolean), right : (String, Int)) -> ((Int, Boolean), (String, Int))
  (left, right)

relay is fn (value : (((Int, Boolean), (String, Int)), Int)) -> (((Int, Boolean), (String, Int)), Int)
  value

first is combine ((1, true), ("two", 3))
last is combine ((1, true), ("two", 4))
point is Coordinates first
deep is relay (first, 5)
p is Position at 2 (7, ("pair", 8))
q is Position at 0 (7, ("pair", 8))
(deep, point, first = ((1, true), ("two", 3)),
 first != last, deep = (last, 5), deep = (first, 5),
 point = (Coordinates last), point = (Coordinates first),
 point != Absent, point = (Label "two"), Amount 42,
 p, position p, p = q, p = (Position at 2 (7, ("pair", 8))))
