use language (version is v0.1)

make-values is fn (item : String) -> ((String, Boolean), (String, Boolean))
  ((item, true), (item concat "", true))

text is { ((a, b), (a, b)) } a concat "!"
number is { (n, (n, _)), n } n + 1
flag is { x, x } x
unit is { (value, value) } value
row is { (done, done), (effects, effects) } done

(text (make-values "é月"), number ((41, (41, true)), 41),
 flag (false, false), unit ((), ()), row ((Completed, Completed), (Effects (), Effects ())))
