use language (version is v0.1)

# TK-VFS-DIRECTORY-001. A span holds the first index, exclusive end
# and complete byte count. The adapter owns the native representation.
pub DirectoryPlan is Union
  RecordSpan : (Int, Int, Int)
  DirectoryEnd
  ShortRequest
  ShortStaging
  InvalidDirectoryInput

# A later, smaller record cannot fill a gap left by an earlier record.
extend-span is fn ((next : Int, used : Int, scanning : Boolean, width : Int, requested : Int, staging : Int)) -> (Int, Int, Boolean)
  total is used + width
  scanning and ((total <= requested) and (total <= staging))
    true then (next + 1, total, true)
    false then (next, used, false)

finish-span is fn (start : Int, (next : Int, used : Int, scanning : Boolean)) -> DirectoryPlan
  RecordSpan (start, next, used)

plan-prefix is fn ((rest : List Int, start : Int, first : Int, requested : Int, staging : Int)) -> DirectoryPlan
  initial is (start + 1, first, true)
  span is rest fold initial { (next, used, scanning), width } extend-span (next, used, scanning, width, requested, staging)
  finish-span (start, span)

check-staging is fn ((rest : List Int, start : Int, first : Int, requested : Int, staging : Int)) -> DirectoryPlan
  first > staging
    true then ShortStaging
    false then plan-prefix (rest, start, first, requested, staging)

check-request is fn ((rest : List Int, start : Int, first : Int, requested : Int, staging : Int)) -> DirectoryPlan
  first > requested
    true then ShortRequest
    false then check-staging (rest, start, first, requested, staging)

plan-suffix is fn ((remaining : List Int, start : Int, requested : Int, staging : Int)) -> DirectoryPlan
  remaining
    Empty then DirectoryEnd
    Entry (first, rest) then check-request (rest, start, first, requested, staging)

pub plan-directory is fn ((widths : List Int, start : Int, requested : Int, staging : Int)) -> DirectoryPlan
  count : Int is entry-count widths
  position-ok is (start >= 0) and (start <= count)
  space-ok is (requested >= 0) and (staging >= 0)
  widths-ok is widths fold true { ok, width } ok and (width > 0)
  (position-ok and space-ok) and widths-ok
    true then plan-suffix (widths select-index (start .. count), start, requested, staging)
    false then InvalidDirectoryInput

pub DirectoryAttempt is Union
  Advanced : (DirectoryPlan, Int)
  Retained : (DirectoryPlan, Int)

transfer-span is fn ((start : Int, next : Int, used : Int), complete : Boolean) -> DirectoryAttempt
  plan is RecordSpan (start, next, used)
  complete
    true then Advanced (plan, next)
    false then Retained (plan, start)

# Model a single serialized attempt. The caller retains the snapshot
# and supplies the transfer observation. This computes no native effects.
pub directory-step is fn ((widths : List Int, start : Int, requested : Int, staging : Int, complete : Boolean)) -> DirectoryAttempt
  plan is plan-directory (widths, start, requested, staging)
  plan
    RecordSpan span then transfer-span (span, complete)
    otherwise Retained (plan, start)

# TK-VFS-DIRECTORY-RESUME-001. Count every match in the retained
# listing, including any duplicate after the last returned record.
visit-cookie is fn ((index : Int, hits : Int, position : Int, wanted : Int, cookie : Int)) -> (Int, Int, Int)
  next is index + 1
  cookie = wanted
    true then (next, hits + 1, next)
    false then (next, hits, position)

unique-position is fn ((count : Int, hits : Int, position : Int)) -> Optional Int
  missing : Optional Int is None
  hits = 1
    true then Some position
    false then missing

pub directory-resume is fn (cookies : List Int, wanted : Int) -> Optional Int
  result is cookies fold (0, 0, 0) { (index, hits, position), cookie } visit-cookie (index, hits, position, wanted, cookie)
  unique-position result
