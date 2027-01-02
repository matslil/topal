use language (version is v0.1)
# TOPAL-BOOT-PROFILE-008. Each new immutable cell keeps its
# predecessor reachable. A repeated byte cannot share any tails.
extend is fn (source : String, previous : List String) -> List String
  (unicode-scalar-characters source) fold previous { prior, ch } prior prepend ("" concat ch)

solve is fn (source : String) -> String
  first is source extend (Empty String)
  second is source extend first
  third is source extend second
  fourth is source extend third
  fifth is source extend fourth
  sixth is source extend fifth
  seventh is source extend sixth
  eighth is source extend seventh
  ninth is source extend eighth
  ninth
    Empty then "-"
    Entry (x, rest) then x concat "0123456789abcdef"
