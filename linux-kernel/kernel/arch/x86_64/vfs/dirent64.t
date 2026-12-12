use language (version is v0.1)

# TK-X64-DIRENT-001. One row holds inode, next cookie, type and name.
# The owner provides the visible rows in order. No row is a handle.
record-size is fn (name : List Int) -> Int
  end is 20 + (entry-count name)
  end + ((8 - (end % 8)) % 8)

checked-width is fn ((inode : Int, cookie : Int, kind : Int, name : List Int)) -> Int
  inode-ok is (inode >= 0) and (inode < 18446744073709551616)
  cookie-ok is (cookie >= -9223372036854775808) and (cookie < 9223372036854775808)
  kind-ok is (kind >= 0) and (kind < 16)
  length is entry-count name
  size-ok is (length > 0) and (length <= 255)
  name-ok is name fold true { ok, b } ok and (((b > 0) and (b <= 255)) and (not (b = 47)))
  ((inode-ok and cookie-ok) and kind-ok) and (size-ok and name-ok)
    true then record-size name
    false then 0

pub dirent64-widths is fn (rows : List (Int, Int, Int, List Int)) -> Optional List Int
  absent : Optional List Int is None
  empty : List Int is Empty
  widths is rows fold empty { result, row } result append (checked-width row)
  valid is widths fold true { ok, width } ok and (width > 0)
  valid
    true then Some widths
    false then absent

# Euclidean division emits a low byte even for a negative signed cookie.
add-octet is fn (bytes : List Int, (high : Int, low : Int)) -> (List Int, Int)
  (bytes append low, high)

octets is fn (bytes : List Int, rest : Int) -> List Int
  bytes

little-endian is fn (value : Int, size : Int) -> List Int
  empty : List Int is Empty
  positions is collect (0 iterate ({ i } i + 1) take-while ({ i } i < size))
  result is positions fold (empty, value) { (bytes, rest), i } add-octet (bytes, rest /% 256)
  octets result

pack-record is fn ((inode : Int, cookie : Int, kind : Int, name : List Int)) -> List Int
  size is record-size name
  numbers is (little-endian (inode, 8)) concat (little-endian (cookie, 8))
  header is (numbers concat (little-endian (size, 2))) append kind
  data is (header concat name) append 0
  used : Int is entry-count data
  padding is collect (used iterate ({ i } i + 1) take-while ({ i } i < size))
  padding fold data { bytes, i } bytes append 0

pack-selected is fn ((bytes : List Int, index : Int, start : Int, end : Int), row : (Int, Int, Int, List Int)) -> (List Int, Int)
  (start <= index) and (index < end)
    true then (bytes concat (pack-record row), index + 1)
    false then (bytes, index + 1)

pack-span is fn (rows : List (Int, Int, Int, List Int), (start : Int, end : Int)) -> List Int
  empty : List Int is Empty
  result is rows fold (empty, 0) { (bytes, index), row } pack-selected ((bytes, index, start, end), row)
  octets result

check-count is fn ((rows : List (Int, Int, Int, List Int), widths : List Int, start : Int, end : Int, count : Int)) -> Optional List Int
  absent : Optional List Int is None
  selected is widths select-index (start .. end)
  size is selected fold 0 { total, width } total + width
  size = count
    true then Some (pack-span (rows, (start, end)))
    false then absent

check-span is fn ((rows : List (Int, Int, Int, List Int), widths : List Int, start : Int, end : Int, count : Int)) -> Optional List Int
  absent : Optional List Int is None
  ((start >= 0) and (start < end)) and (end <= (entry-count widths))
    true then check-count (rows, widths, start, end, count)
    false then absent

pub encode-dirents64 is fn ((rows : List (Int, Int, Int, List Int), start : Int, end : Int, count : Int)) -> Optional List Int
  absent : Optional List Int is None
  dirent64-widths rows
    None then absent
    Some widths then check-span (rows, widths, start, end, count)

# TK-VFS-DIRECTORY-TRANSFER-001. No staged bytes for an absent span.
stage-span is fn (rows : List (Int, Int, Int, List Int), (start : Int, end : Int, count : Int)) -> Optional List Int
  encode-dirents64 (rows, start, end, count)

pub stage-dirents64 is fn (rows : List (Int, Int, Int, List Int), selection : Optional (Int, Int, Int)) -> Optional List Int
  absent : Optional List Int is None
  selection
    None then absent
    Some span then stage-span (rows, span)

# TK-VFS-DIRECTORY-LISTING-001. Measure once on open and compare every
# retained width again before supplying even the first record.
pub dirent64-listing is fn (rows : List (Int, Int, Int, List Int)) -> Optional (List (Int, Int, Int, List Int), List Int)
  absent : Optional (List (Int, Int, Int, List Int), List Int) is None
  dirent64-widths rows
    None then absent
    Some widths then Some (rows, widths)

# An unavailable listing must not become an openable empty directory.
pub measure-listing64 is fn (listing : Optional List (Int, Int, Int, List Int)) -> Optional (List (Int, Int, Int, List Int), List Int)
  absent : Optional (List (Int, Int, Int, List Int), List Int) is None
  listing
    None then absent
    Some rows then dirent64-listing rows

stage-measured is fn ((rows : List (Int, Int, Int, List Int), widths : List Int, start : Int, end : Int, count : Int)) -> Optional List Int
  absent : Optional List Int is None
  (dirent64-widths rows) = (Some widths)
    true then check-span (rows, widths, start, end, count)
    false then absent

pub stage-listing64 is fn (page : Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int)) -> Optional List Int
  absent : Optional List Int is None
  page
    None then absent
    Some data then stage-measured data
