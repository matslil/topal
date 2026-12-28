use language (version is v0.1)

# TK-X64-EXEC-AUXILIARY-001. All offsets are relative to the entry
# boundary of the bounded replacement stack. These are ABI values.
pub regions is fn () -> Record (base : Int, arguments : Int, environment : Int, platform : Int, random : Int, filename : Int, limit : Int)
  (base is 8386560, arguments is 544, environment is 800, platform is 1824, random is 1840, filename is 1856, limit is 2048)

pub platform-name is fn () -> List Int
  empty : List Int is Empty
  name is (unicode-scalar-characters "x86_64") fold empty { result, c } result append (unicode-scalar-value c)
  name append 0

# The admitted static ELF, credentials and qemu64-v1 features supply
# scalar facts. Only the three payload references use the stack base.
pub auxiliary is fn () -> List (Int, Int)
  area is regions ()
  base is area base
  empty : List (Int, Int) is Empty
  page is empty append (6, 4096) append (9, 4875648)
  headers is page append (3, 4194368) append (4, 56) append (5, 11)
  program is headers append (31, base + (area filename))
  ids is program append (11, 0) append (12, 0) append (13, 0) append (14, 0)
  process is ids append (23, 0) append (17, 100)
  machine is process append (15, base + (area platform)) append (16, 395049981) append (26, 0)
  loader is machine append (7, 0) append (8, 0)
  loader append (25, base + (area random)) append (0, 0)

pub auxiliary-size is fn () -> Int
  (entry-count (auxiliary ())) * 16

# TK-X64-AUXV-FILE-001. Validate before encoding. A zero value with
# a nonzero tag is ordinary data. Only the last tag may be zero.
word? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

check-pair is fn ((valid : Boolean, ended : Boolean), (tag : Int, value : Int)) -> (Boolean, Boolean)
  admitted is (valid and (not ended)) and ((word? tag) and (word? value))
  final is tag = 0
  (admitted and ((not final) or (value = 0)), final)

terminated? is fn ((valid : Boolean, ended : Boolean)) -> Boolean
  valid and ended

low-octet is fn (bytes : List Int, (rest : Int, low : Int)) -> (List Int, Int)
  (bytes append low, rest)

written is fn (bytes : List Int, rest : Int) -> List Int
  bytes

append-word is fn (bytes : List Int, value : Int) -> List Int
  places is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 8))
  result is places fold (bytes, value) { (output, rest), i } low-octet (output, rest /% 256)
  written result

pub encode-auxv is fn (pairs : List (Int, Int)) -> Optional List Int
  absent : Optional List Int is None
  empty : List Int is Empty
  checked is pairs fold (true, false) { state, pair } check-pair (state, pair)
  terminated? checked
    false then absent
    true then Some (pairs fold empty { result, (tag, value) } append-word (append-word (result, tag), value))

# TK-DEC-591. Both endpoints are whole word boundaries. Encode only
# the slots selected by this page, including any null slots.
slot-index is fn ((quotient : Int, remainder : Int)) -> Int
  quotient

# The hosted List concatenation copies its left operand. Build the
# suffix first so each concatenation copies just one encoded word.
encode-slots is fn (selected : List Int) -> List Int
  empty : List Int is Empty
  reversed is selected fold empty { result, value } result prepend value
  reversed fold empty { result, value } (append-word (empty, value)) concat result

word-slice is fn (
  (start : Int, words : List Int), (low : Int, high : Int)
) -> Optional (Int, List Int)
  missing : Optional (Int, List Int) is None
  first is slot-index ((low - start) /% 8)
  stop is slot-index ((high - start) /% 8)
  selected is words select-index (first .. stop)
  valid is selected fold true { ok, value } ok and (word? value)
  valid
    false then missing
    true then Some (low, encode-slots selected)

later is fn (left : Int, right : Int) -> Int
  left > right
    true then left
    false then right

earlier is fn (left : Int, right : Int) -> Int
  left < right
    true then left
    false then right

page-words is fn (
  (start : Int, words : List Int), (end : Int, base : Int)
) -> Optional (Int, List Int)
  empty : List Int is Empty
  low is later (start, base)
  high is earlier (end, base + 4096)
  low < high
    false then Some (base, empty)
    true then word-slice ((start, words), (low, high))

pub stack-word-page is fn ((start : Int, words : List Int), base : Int) -> Optional (Int, List Int)
  missing : Optional (Int, List Int) is None
  end is start + ((entry-count words) * 8)
  vector is ((start > 0) and ((start % 16) = 0)) and ((end > start) and (end <= 18446744073709551616))
  page is (word? base) and ((base % 4096) = 0)
  vector and page
    false then missing
    true then page-words ((start, words), (end, base))
