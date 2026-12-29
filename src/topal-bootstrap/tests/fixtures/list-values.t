use language (version is v0.1)
xs : List Int is Entry (7, Entry (12, Empty))
copy : List Int is Entry (7, Entry (12, Empty))
words : List String is Entry ("a", Entry ("Topal", Empty))
flags : List Boolean is Entry (false, Empty)
units : List Unit is Entry ((), Empty)
ordered is (one 7) append 12
both is (one 7) concat (one 12)
(xs, xs = copy, xs != (xs prepend 7), words, flags, units, empty List Int, first xs, first (empty List Int), ordered = xs, both = xs, xs reverse, first flags, one true, first units, words = words, flags != (one true))
