use language (version is v0.1)

# TK-X64-ELF-AUXV-001. All addresses are ABI values supplied by the
# layout and stack owners. None is used for a memory access.
word? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

extent? is fn (start : Int, count : Int) -> Boolean
  (word? start) and ((start + count) <= 18446744073709551616)

# The interpreter can move down. Only its displacement uses a signed
# difference before conversion to the native unsigned word.
displacement? is fn (base : Int, initial : Int) -> Boolean
  bounded is (base > -18446744073709551616) and (base < 18446744073709551616)
  possible is (word? initial) and (word? (initial - base))
  (bounded and possible) and ((base % 4096) = 0)

no-fields is fn () -> Optional (Int, Int, Int, Int, Int, Int)
  missing : Optional (Int, Int, Int, Int, Int, Int) is None
  missing

file-fields is fn (
  (page : Int, entry : Int, table : Int, count : Int, initial : Int, base : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  header is ((count > 0) and (count <= 1170)) and (extent? (table, count * 56))
  native is (page = 4096) and (word? entry)
  (native and header) and (displacement? (base, initial))
    false then no-fields ()
    true then Some (page, table, 56, count, base % 18446744073709551616, entry)

# In native order, the caller supplies the flags between base and entry.
pub auxiliary-file-fields is fn (startup : Optional (Int, Int, Int, Int, Int, Int)) -> Optional (Int, Int, Int, Int, Int, Int)
  startup
    None then no-fields ()
    Some data then file-fields data
