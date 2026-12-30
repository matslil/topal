use language (version is v0.1)

make-values is fn (base : Int) -> (Int, (Int, Int))
  (base, (base + 1, base + 2))

pick is fn (offset : Int) -> Int
  operation : Function is { ((left, _), (_, tail)) } left + tail + offset
  operation ((10, 11), (20, 31))

apply is fn (operation : Function) -> Int
  operation (make-values 13)

first is 99
delta is 2
sum is { (first, (middle, last)) } first + middle + last
mixed is { extra, (left, (_, right)) } extra + left + right + delta
join is { ((a, b), c) } a concat b concat c
row is { (done, (n, _)) } done

(apply sum, pick 1, mixed (10, (20, (30, 10))),
 join (("To", "pa"), "l"), row (Completed, (4, true)), sum, mixed)
