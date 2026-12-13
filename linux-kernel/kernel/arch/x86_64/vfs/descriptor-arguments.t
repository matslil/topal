use language (version is v0.1)

# TK-X64-DESCRIPTOR-ARGUMENTS-001. A model input is a register image.
word? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

low-word is fn (value : Int) -> Int
  value % 4294967296

pub decode-descriptor is fn (word : Int) -> Optional Int
  absent : Optional Int is None
  word? word
    true then Some (low-word word)
    false then absent

# These predicates operate on words after the register-domain check.
pub dup3-flags? is fn (flags : Int) -> Boolean
  low is low-word flags
  low = 0
    true then true
    false then low = 524288

different? is fn (source : Int, target : Int) -> Boolean
  (low-word source) = (low-word target)
    true then false
    false then true

pub dup3-valid? is fn ((source : Int, target : Int, flags : Int)) -> Boolean
  dup3-flags? flags
    true then different? (source, target)
    false then false

invalid-words is fn () -> Record (source : Optional Int, target : Int, distinct : Boolean, close : Optional Boolean)
  no-source : Optional Int is None
  no-flag : Optional Boolean is None
  (source is no-source, target is 0, distinct is false, close is no-flag)

pub decode-dup2 is fn (source : Int, target : Int) -> Record (source : Optional Int, target : Int, distinct : Boolean, close : Optional Boolean)
  (word? source) and (word? target)
    false then invalid-words ()
    true then (source is Some (low-word source), target is low-word target, distinct is false, close is Some false)

dup3-flag is fn ((source : Int, target : Int, flags : Int)) -> Optional Boolean
  absent : Optional Boolean is None
  dup3-valid? (source, target, flags)
    false then absent
    true then Some ((low-word flags) = 524288)

pub decode-dup3 is fn ((source : Int, target : Int, flags : Int)) -> Record (source : Optional Int, target : Int, distinct : Boolean, close : Optional Boolean)
  ((word? source) and (word? target)) and (word? flags)
    false then invalid-words ()
    true then (source is Some (low-word source), target is low-word target, distinct is true, close is dup3-flag (source, target, flags))

# TK-X64-DESCRIPTOR-RESULT-001. Native signed results for the bounded profile.
pub descriptor-results is fn () -> Record (limit : Int, last-status : Int, close-bit : Int, bad-descriptor : Int, bad-argument : Int, exhausted : Int)
  (limit is 16, last-status is 4294967295, close-bit is 1, bad-descriptor is -9, bad-argument is -22, exhausted is -24)

# TK-X64-DESCRIPTOR-HANDOFF-001. Input, output, error and the
# already reopened executable. The capacity comes from descriptor-results.
standard-streams is fn () -> List (Int, Int)
  empty : List (Int, Int) is Empty
  empty append (1, 0) append (2, 1) append (3, 1)

initial-descriptions is fn () -> List (Int, Int)
  (standard-streams ()) append (4, 32768)

pub descriptor-inheritance is fn () -> Record (file-slot : Int, file-owner : Int, statuses : List Int)
  empty : List Int is Empty
  words is (initial-descriptions ()) fold empty { result, (id, status) } result append status
  (file-slot is 3, file-owner is 4, statuses is words)

pub descriptor-inherited-owners is fn (streams : List (Int, Int), member : Optional (Int, Int)) -> List (Int, Int)
  empty : List (Int, Int) is Empty
  member
    None then empty
    Some pair then streams append pair

# TK-X64-CONSOLE-STAT-001. A number reused by another owner grants
# no console identity. Unknown and non-console owners stay unselected.
pub descriptor-console is fn (initial : List (Int, Int), observed : Record (missing : Boolean, owner : Optional (Int, Int))) -> Record (missing : Boolean, console : Boolean)
  ready is initial = (initial-descriptions ())
  valid is ready and (not (observed missing))
  observed owner
    None then (missing is ready and (observed missing), console is false)
    Some pair then (missing is false, console is valid and ((standard-streams ()) contains-entry pair))

# TK-X64-DESCRIPTOR-SEEK-001. Descriptor and selector are unsigned
# native ints. Only the displacement uses every bit of its register.
pub DescriptorSeek is Union
  SeekError : Int
  SeekOwner : ((Int, Int), Int, Int)
  SeekUnavailable

signed-offset is fn (word : Int) -> Int
  word > 9223372036854775807
    true then word - 18446744073709551616
    false then word

admitted-seek is fn ((stream : Boolean, reference : (Int, Int)), (offset : Int, mode : Int)) -> DescriptorSeek
  stream
    true then SeekError -29
    false then SeekOwner (reference, signed-offset offset, mode)

select-seek-mode is fn (target : (Boolean, (Int, Int)), (offset : Int, mode : Int)) -> DescriptorSeek
  mode > 4
    true then SeekError -22
    false then admitted-seek (target, (offset, mode))

seek-owner? is fn ((id : Int, status : Int), (owner : Int, serial : Int)) -> Boolean
  valid is (id > 4) or ((initial-descriptions ()) contains-entry (id, status))
  valid and ((owner = id) and (serial > 0))

live-seek is fn ((missing : Boolean, owner : (Int, Int), reference : (Int, Int)), words : (Int, Int)) -> DescriptorSeek
  stream is (standard-streams ()) contains-entry owner
  (not missing) and (seek-owner? (owner, reference))
    false then SeekUnavailable
    true then select-seek-mode ((stream, reference), words)

absent-seek is fn (missing : Boolean) -> DescriptorSeek
  missing
    true then SeekError -9
    false then SeekUnavailable

missing-seek is fn (missing : Boolean, owner : Optional (Int, Int)) -> DescriptorSeek
  owner
    Some pair then SeekUnavailable
    None then absent-seek missing

referenced-seek is fn ((missing : Boolean, owner : Optional (Int, Int), reference : (Int, Int)), words : (Int, Int)) -> DescriptorSeek
  owner
    None then SeekUnavailable
    Some pair then live-seek ((missing, pair, reference), words)

observed-seek is fn (source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int)), words : (Int, Int)) -> DescriptorSeek
  source reference
    None then missing-seek (source missing, source owner)
    Some pair then referenced-seek ((source missing, source owner, pair), words)

pub descriptor-seek is fn ((initial : List (Int, Int), source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))), (offset : Int, mode : Int)) -> DescriptorSeek
  valid is (word? offset) and (word? mode)
  valid and (initial = (initial-descriptions ()))
    false then SeekUnavailable
    true then observed-seek (source, (offset, low-word mode))

seek-request is fn ((reference : (Int, Int), offset : Int, mode : Int)) -> Record (reference : Optional (Int, Int), offset : Int, start : Boolean, current : Boolean, end : Boolean, data : Boolean, hole : Boolean)
  (reference is Some reference, offset is offset, start is mode = 0, current is mode = 1, end is mode = 2, data is mode = 3, hole is mode = 4)

pub descriptor-seek-request is fn (plan : DescriptorSeek) -> Record (reference : Optional (Int, Int), offset : Int, start : Boolean, current : Boolean, end : Boolean, data : Boolean, hole : Boolean)
  absent : Optional (Int, Int) is None
  plan
    SeekOwner values then seek-request values
    otherwise (reference is absent, offset is 0, start is false, current is false, end is false, data is false, hole is false)

seek-position is fn ((reference : (Int, Int), offset : Int, mode : Int), position : Int) -> Boolean
  fits is (position >= 0) and (position <= 9223372036854775807)
  direct is (mode = 0) or (mode = 3)
  absolute is (not direct) or (position = offset)
  hole is (not (mode = 4)) or ((offset >= 0) and (position > offset))
  (fits and absolute) and hole

checked-position is fn (request : ((Int, Int), Int, Int), (value : Int, failed : Boolean)) -> Optional Int
  absent : Optional Int is None
  (not failed) and (seek-position (request, value))
    true then Some value
    false then absent

seek-errno is fn (extent : Boolean) -> Optional Int
  extent
    true then Some -6
    false then Some -22

seek-failure is fn (extent : Boolean, (invalid : Boolean, missing : Boolean)) -> Optional Int
  absent : Optional Int is None
  (extent = missing) and (not (invalid = missing))
    true then seek-errno extent
    false then absent

owner-seek-result is fn ((reference : (Int, Int), offset : Int, mode : Int), result : Record (position : Optional Int, invalid : Boolean, no-extent : Boolean)) -> Optional Int
  extent is mode >= 3
  result position
    Some position then checked-position ((reference, offset, mode), (position, (result invalid) or (result no-extent)))
    None then seek-failure (extent, (result invalid, result no-extent))

unclaimed-error is fn (error : Int, claimed : Boolean) -> Optional Int
  absent : Optional Int is None
  claimed
    true then absent
    false then Some error

early-seek-result is fn (error : Int, result : Record (position : Optional Int, invalid : Boolean, no-extent : Boolean)) -> Optional Int
  absent : Optional Int is None
  result position
    Some value then absent
    None then unclaimed-error (error, (result invalid) or (result no-extent))

pub descriptor-seek-result is fn (plan : DescriptorSeek, result : Record (position : Optional Int, invalid : Boolean, no-extent : Boolean)) -> Optional Int
  absent : Optional Int is None
  plan
    SeekUnavailable then absent
    SeekError error then early-seek-result (error, result)
    SeekOwner request then owner-seek-result (request, result)
