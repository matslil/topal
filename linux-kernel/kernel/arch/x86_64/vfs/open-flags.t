use language (version is v0.1)

# TK-X64-OPEN-FLAGS-001. Decode the unsigned register image only for the
# immutable view. The slot bit never enters the shared status candidate.
pub BootFlags is Union
  ReadOnlyOpen : (Boolean, Boolean, Int)
  WriteOnlyOpen : (Boolean, Boolean)
  ReadWriteOpen : (Boolean, Boolean)
  OutsideOpenProfile
  InvalidFlagWord

flag? is fn ((quotient : Int, remainder : Int)) -> Boolean
  (quotient % 2) = 1

included is fn (present : Boolean, value : Int) -> Int
  present
    true then value
    false then 0

by-access is fn ((mode : Int, directory : Boolean, close : Boolean, status : Int)) -> BootFlags
  mode
    = 0 then ReadOnlyOpen (directory, close, status)
    = 1 then WriteOnlyOpen (directory, close)
    = 2 then ReadWriteOpen (directory, close)
    otherwise OutsideOpenProfile

no-follow? is fn (low : Int) -> Boolean
  flag? (low /% 131072)

# Rebuild the admitted bits so even a single unknown bit rejects.
decode-low is fn (low : Int) -> BootFlags
  mode is low % 4
  no-tty is flag? (low /% 256)
  nonblocking is flag? (low /% 2048)
  large is flag? (low /% 32768)
  directory is flag? (low /% 65536)
  no-follow is no-follow? low
  close is flag? (low /% 524288)
  shared is ((included (nonblocking, 2048)) + (included (directory, 65536))) + (included (no-follow, 131072))
  other is ((included (no-tty, 256)) + (included (large, 32768))) + (included (close, 524288))
  low = ((mode + shared) + other)
    true then by-access (mode, directory, close, shared + 32768)
    false then OutsideOpenProfile

pub boot-open-flags is fn (word : Int) -> BootFlags
  (word >= 0) and (word < 18446744073709551616)
    true then decode-low (word % 4294967296)
    false then InvalidFlagWord

read-intent is fn ((directory : Boolean, close : Boolean, status : Int)) -> Optional (Boolean, Boolean, Boolean)
  Some (false, directory, close)

write-intent is fn ((directory : Boolean, close : Boolean)) -> Optional (Boolean, Boolean, Boolean)
  Some (true, directory, close)

pub boot-open-intent is fn (flags : BootFlags) -> Optional (Boolean, Boolean, Boolean)
  absent : Optional (Boolean, Boolean, Boolean) is None
  flags
    ReadOnlyOpen data then read-intent data
    WriteOnlyOpen data then write-intent data
    ReadWriteOpen data then write-intent data
    otherwise absent

# TK-X64-OPEN-LINK-001. A write has no status candidate. Recover the
# last-component choice from the very word which passed admission.
linked-intent is fn ((write : Boolean, directory : Boolean, close : Boolean), low : Int) -> Optional (Boolean, Boolean, Boolean, Boolean)
  Some (write, directory, close, not (no-follow? low))

pub boot-linked-intent is fn (word : Int) -> Optional (Boolean, Boolean, Boolean, Boolean)
  absent : Optional (Boolean, Boolean, Boolean, Boolean) is None
  boot-open-intent (boot-open-flags word)
    None then absent
    Some facts then linked-intent (facts, word % 4294967296)

read-status is fn ((directory : Boolean, close : Boolean, status : Int)) -> Optional Int
  Some status

pub boot-open-status is fn (flags : BootFlags) -> Optional Int
  absent : Optional Int is None
  flags
    ReadOnlyOpen data then read-status data
    otherwise absent

# TK-X64-OPEN-RESULT-001. Reuse the descriptor binding's EBADF.
pub boot-open-errors is fn (bad-descriptor : Int) -> Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int)
  (inaccessible is -14, too-long is -36, missing is -2, invalid-base is bad-descriptor, not-directory is -20, directory-write is -21, read-only is -30)

# TK-X64-OPENAT-BASE-001. Only AT_FDCWD chooses the current directory.
pub boot-open-base is fn () -> Record (current : Boolean, descriptor : Optional Int)
  absent : Optional Int is None
  (current is true, descriptor is absent)

open-base-word is fn (low : Int) -> Record (current : Boolean, descriptor : Optional Int)
  low = 4294967196
    true then boot-open-base ()
    false then (current is false, descriptor is Some low)

pub boot-openat-base is fn (word : Int) -> Record (current : Boolean, descriptor : Optional Int)
  absent : Optional Int is None
  (word >= 0) and (word < 18446744073709551616)
    true then open-base-word (word % 4294967296)
    false then (current is false, descriptor is absent)
