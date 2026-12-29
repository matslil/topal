use language (version is v0.1)
sum is fn (xs : List Int) -> Int
  xs fold 0 { total, n } total + n
add is fn (n : Int, xs : List Int) -> List Int
  xs prepend n
select is fn (xs : List Boolean) -> Boolean
  xs
    Empty then true
    Entry (front, remaining) then front
empty : List Int is Empty
items is empty prepend 9
more is 12 add items
flags : List Boolean is Entry (false, Empty)
units : List Unit is Entry ((), Entry ((), Empty))
words : List String is Entry ("é", Empty)
(sum more, sum empty, entry-count items, entry-count more, empty? empty, empty? more, select flags, entry-count units, empty? words)
