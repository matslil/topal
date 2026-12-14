use language (version is v0.1)
use library checksums (version is v0.1)

# TK-DEC-473. Interpret only plain leaves with file types and metadata
# checksums. The caller supplies the checked inode's checksum seed.
pub Integrity is Enum (InvalidBlock, UnsupportedDirectory, InvalidTail, WrongChecksum, VerifiedLeaf)

valid-size? is fn (size : Int) -> Boolean
  sizes is collect (1024 iterate ({ n } n * 2) take-while ({ n } n <= 65536))
  sizes fold false { found, n } found or (n = size)

plain? is fn (features : Int, flags : Int) -> Boolean
  typed is (features % 4) >= 2
  extra is (features % 8192) >= 4096
  encrypted is (flags % 4096) >= 2048
  indexed is (flags % 8192) >= 4096
  inline is (flags % 536870912) >= 268435456
  folded is (flags % 2147483648) >= 1073741824
  simple is not ((encrypted or indexed) or (inline or folded))
  (typed and (not extra)) and simple

value is fn ((total : Int, scale : Int)) -> Int
  total

little is fn ((bytes : List Int, start : Int, width : Int)) -> Int
  field is bytes select-index (start .. (start + width))
  value (field fold (0, 1) { (n, scale), b } (n + (scale * b), scale * 256))

matches is fn (expected : Int, measured : Int) -> Integrity
  expected = measured
    true then VerifiedLeaf
    false then WrongChecksum

measure is fn ((seed : Int, expected : Int), bytes : List Int) -> Integrity
  checksums crc32c crc32c (seed, bytes)
    None then InvalidBlock
    Some residue then matches (expected, residue)

check-tail is fn ((seed : Int, end : Int, bytes : List Int), tail : List Int) -> Integrity
  octets is tail fold true { ok, b } ok and ((b >= 0) and (b < 256))
  reserved is ((little (tail, 0, 4)) = 0) and ((little (tail, 6, 1)) = 0)
  marker is ((little (tail, 4, 2)) = 12) and ((little (tail, 7, 1)) = 222)
  octets and (reserved and marker)
    false then InvalidTail
    true then measure ((seed, little (tail, 8, 4)), bytes select-index (0 .. end))

check-format is fn ((size : Int, features : Int, flags : Int, seed : Int), bytes : List Int) -> Integrity
  end is size - 12
  plain? (features, flags)
    false then UnsupportedDirectory
    true then check-tail ((seed, end, bytes), bytes select-index (end .. size))

pub inspect is fn ((size : Int, features : Int, flags : Int, seed : Int), bytes : List Int) -> Integrity
  exact is (valid-size? size) and ((entry-count bytes) = size)
  words is ((features >= 0) and (features < 4294967296)) and ((flags >= 0) and (flags < 4294967296))
  exact and words
    false then InvalidBlock
    true then check-format ((size, features, flags, seed), bytes)
