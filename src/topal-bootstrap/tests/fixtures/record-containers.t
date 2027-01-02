use language (version is v0.1)

names : List String is Entry ("月", Entry ("Ada", Empty))
flags : List Boolean is Entry (true, Empty)
label : Optional String is Some "first"
extra : Optional Int is None
base is (names is names, label is label, flags is flags, extra is extra)
updated is base with (extra is Some 42, flags is empty List Boolean)
(base flags, updated names, updated label, updated flags, base extra, updated extra)
