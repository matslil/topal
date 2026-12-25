use language (version is v0.1)
use library policy (version is v0.1)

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

# LK-X64-AUXV-002. The reports distinguish unavailable observations
# from a known absence of the vDSO, descriptor or restartable sequences.
no-vector is fn () -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  absent

small-word? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 4294967296)

indicator is fn (enabled : Boolean) -> Int
  enabled
    true then 1
    false then 0

vdso? is fn (observed : Optional Int) -> Boolean
  observed
    None then true
    Some address then (word? address) and ((address % 4096) = 0)

descriptor? is fn (observed : Optional Int) -> Boolean
  observed
    None then true
    Some descriptor then (descriptor >= 0) and (descriptor < 2147483648)

machine? is fn ((first : Int, second : Int, minimum : Int, vdso : Optional Int, restart : Boolean)) -> Boolean
  masks is (small-word? first) and (small-word? second)
  stack is (minimum > 0) and (word? minimum)
  masks and (stack and (vdso? vdso))

task? is fn ((user : Int, effective : Int, group : Int, active : Int, secure : Boolean, preserve : Boolean, fd : Optional Int)) -> Boolean
  users is (small-word? user) and (small-word? effective)
  groups is (small-word? group) and (small-word? active)
  (users and groups) and (descriptor? fd)

payloads? is fn ((random : Int, filename : Int, platform : Int)) -> Boolean
  (extent? (random, 16)) and ((extent? (filename, 1)) and (extent? (platform, 7)))

# A configured vDSO comes before the minimum signal stack requirement.
architecture is fn (vdso : Optional Int, minimum : Int) -> List (Int, Int)
  initial : List (Int, Int) is Empty
  vdso
    None then initial append (51, minimum)
    Some address then initial append (33, address) append (51, minimum)

file-entries is fn (
  (prefix : List (Int, Int), mask : Int, preserve : Boolean),
  (page : Int, table : Int, width : Int, count : Int, base : Int, entry : Int)
) -> List (Int, Int)
  machine is prefix append (16, mask) append (6, page) append (17, 100)
  headers is machine append (3, table) append (4, width) append (5, count)
  headers append (7, base) append (8, indicator preserve) append (9, entry)

payload-entries is fn (
  (entries : List (Int, Int), mask : Int),
  (random : Int, filename : Int, platform : Int)
) -> List (Int, Int)
  entries append (25, random) append (26, mask) append (31, filename) append (15, platform)

descriptor-entry is fn (entries : List (Int, Int), fd : Optional Int) -> List (Int, Int)
  fd
    None then entries
    Some descriptor then entries append (2, descriptor)

terminate is fn (entries : List (Int, Int), restart : Boolean) -> Optional List (Int, Int)
  restart
    false then Some (entries append (0, 0))
    true then Some (entries append (27, 33) append (28, 64) append (0, 0))

task-entries is fn (
  (prefix : List (Int, Int), first : Int, second : Int, restart : Boolean, fields : (Int, Int, Int, Int, Int, Int), locations : (Int, Int, Int)),
  (user : Int, effective : Int, group : Int, active : Int, secure : Boolean, preserve : Boolean, fd : Optional Int)
) -> Optional List (Int, Int)
  image is file-entries ((prefix, first, preserve), fields)
  users is image append (11, user) append (12, effective)
  ids is users append (13, group) append (14, active) append (23, indicator secure)
  rest is payload-entries ((ids, second), locations)
  terminate (descriptor-entry (rest, fd), restart)

machine-entries is fn (
  (first : Int, second : Int, minimum : Int, vdso : Optional Int, restart : Boolean),
  (fields : (Int, Int, Int, Int, Int, Int), task : (Int, Int, Int, Int, Boolean, Boolean, Optional Int), locations : (Int, Int, Int))
) -> Optional List (Int, Int)
  prefix is architecture (vdso, minimum)
  task-entries ((prefix, first, second, restart, fields, locations), task)

vector-entries is fn (
  (fields : (Int, Int, Int, Int, Int, Int), machine : (Int, Int, Int, Optional Int, Boolean), task : (Int, Int, Int, Int, Boolean, Boolean, Optional Int)),
  locations : (Int, Int, Int)
) -> Optional List (Int, Int)
  (machine? machine) and ((task? task) and (payloads? locations))
    false then no-vector ()
    true then machine-entries (machine, (fields, task, locations))

with-task is fn (
  (fields : (Int, Int, Int, Int, Int, Int), machine : (Int, Int, Int, Optional Int, Boolean), task : (Int, Int, Int, Int, Boolean, Boolean, Optional Int)),
  locations : Optional (Int, Int, Int)
) -> Optional List (Int, Int)
  locations
    None then no-vector ()
    Some data then vector-entries ((fields, machine, task), data)

with-machine is fn (
  (fields : (Int, Int, Int, Int, Int, Int), machine : (Int, Int, Int, Optional Int, Boolean)), report : Record (machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), payloads : Optional (Int, Int, Int))
) -> Optional List (Int, Int)
  report task
    None then no-vector ()
    Some task then with-task ((fields, machine, task), report payloads)

with-fields is fn (
  fields : (Int, Int, Int, Int, Int, Int), report : Record (machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), payloads : Optional (Int, Int, Int))
) -> Optional List (Int, Int)
  report machine
    None then no-vector ()
    Some machine then with-machine ((fields, machine), report)

pub native-auxiliary is fn (
  startup : Optional (Int, Int, Int, Int, Int, Int), report : Record (machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), payloads : Optional (Int, Int, Int))
) -> Optional List (Int, Int)
  auxiliary-file-fields startup
    None then no-vector ()
    Some fields then with-fields (fields, report)

pub native-auxv-bytes is fn (
  startup : Optional (Int, Int, Int, Int, Int, Int), report : Record (machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), payloads : Optional (Int, Int, Int))
) -> Optional List Int
  missing : Optional List Int is None
  native-auxiliary (startup, report)
    None then missing
    Some pairs then policy exec-auxiliary encode-auxv pairs

# Retain the encoded bytes only for the image named by both the
# checked placement and the owner of the input reports.
no-saved-vector is fn () -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  absent

retain-vector is fn ((life : Int, generation : Int), observed : Optional List Int) -> Optional (Int, Int, List Int)
  observed
    None then no-saved-vector ()
    Some bytes then Some (life, generation, bytes)

check-owner is fn (
  (life : Int, generation : Int, page : Int, entry : Int, table : Int, count : Int, initial : Int, base : Int),
  (owner : (Int, Int), report : Record (machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), payloads : Optional (Int, Int, Int)))
) -> Optional (Int, Int, List Int)
  valid is (life > 0) and (generation > 0)
  valid and (owner = (life, generation))
    false then no-saved-vector ()
    true then retain-vector (owner, native-auxv-bytes (Some (page, entry, table, count, initial, base), report))

pub saved-image-auxv is fn (
  image : Optional (Int, Int, Int, Int, Int, Int, Int, Int),
  (owner : (Int, Int), report : Record (machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), payloads : Optional (Int, Int, Int)))
) -> Optional (Int, Int, List Int)
  image
    None then no-saved-vector ()
    Some data then check-owner (data, (owner, report))

# TK-X64-ELF-STACK-001. Walk already copied octets. Each zero ends
# one string, including an empty one. Never read through an address.
octet? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 256)

next-string is fn (
  (at : Int, first : Boolean, valid : Boolean, starts : List Int),
  value : Int
) -> (Int, Boolean, Boolean, List Int)
  ok is valid and (octet? value)
  first
    true then (at + 1, value = 0, ok, starts append at)
    false then (at + 1, value = 0, ok, starts)

string-locations is fn (start : Int, bytes : List Int) -> Optional List Int
  empty : List Int is Empty
  result is bytes fold (start, true, true, empty) { state, value } next-string (state, value)
  complete-strings result

complete-strings is fn ((at : Int, ended : Boolean, valid : Boolean, starts : List Int)) -> Optional List Int
  missing : Optional List Int is None
  valid and ended
    true then Some starts
    false then missing

vector-words is fn (arguments : List Int, environment : Optional List Int) -> Optional List Int
  missing : Optional List Int is None
  empty : List Int is Empty
  count : Int is entry-count arguments
  argv is ((empty append count) concat arguments) append 0
  environment
    None then missing
    Some env then Some ((argv concat env) append 0)

join-words is fn (args : Optional List Int, env : Optional List Int) -> Optional List Int
  missing : Optional List Int is None
  args
    None then missing
    Some values then vector-words (values, env)

# The upper bound is the exclusive end of the packed environment.
# The copy owner supplies at least the normalized first argument.
pub stack-vector-words is fn (
  (start : Int, limit : Int), (arguments : List Int, environment : List Int)
) -> Optional List Int
  missing : Optional List Int is None
  env is start + (entry-count arguments)
  fits is (env + (entry-count environment)) = limit
  valid is ((start > 0) and (env > start)) and ((word? limit) and fits)
  valid
    false then missing
    true then join-words (string-locations (start, arguments), string-locations (env, environment))

# Reserve the words and encoded auxiliary vector together. The
# auxiliary bytes belong to this image and are also the procfs copy.
pub ImageStack is Union
  NoImageStack
  StackImage : ((Int, Int), Int, List Int, List Int, List (Int, List Int))

align-entry is fn (position : Int) -> Int
  position - (position % 16)

one-name? is fn (start : Int, name : List Int) -> Boolean
  string-locations (start, name)
    None then false
    Some names then ((entry-count names) = 1) and ((entry-count name) > 1)

random-bytes? is fn (values : List Int) -> Boolean
  valid is values fold true { ok, value } ok and (octet? value)
  valid and ((entry-count values) = 16)

entry-position is fn (
  (low : Int, random : Int, words : List Int, payloads : List (Int, List Int)),
  (life : Int, generation : Int, bytes : List Int)
) -> ImageStack
  size is ((entry-count words) * 8) + (entry-count bytes)
  position is align-entry (random - size)
  position < low
    true then NoImageStack
    false then StackImage ((life, generation), position, words, bytes, payloads)

with-vector is fn (
  (low : Int, random : Int, words : List Int, payloads : List (Int, List Int)),
  saved : Optional (Int, Int, List Int)
) -> ImageStack
  saved
    None then NoImageStack
    Some record then entry-position ((low, random, words, payloads), record)

with-words is fn (
  (low : Int, random : Int, words : Optional List Int, payloads : List (Int, List Int)),
  saved : Optional (Int, Int, List Int)
) -> ImageStack
  words
    None then NoImageStack
    Some entries then with-vector ((low, random, entries, payloads), saved)

# The owner supplies a reserved window and the already chosen x86
# adjustment. All locations are computed from this one copied input.
pub image-stack is fn (
  (image : Optional (Int, Int, Int, Int, Int, Int, Int, Int), owner : (Int, Int), low : Int, high : Int, adjustment : Int),
  copy : Record (machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), arguments : List Int, environment : List Int, filename : List Int, entropy : List Int)
) -> ImageStack
  filename is high - (entry-count (copy filename))
  env is filename - (entry-count (copy environment))
  args is env - (entry-count (copy arguments))
  name is policy exec-auxiliary platform-name ()
  platform is (align-entry (args - adjustment)) - (entry-count name)
  random is platform - 16
  within is ((low > 0) and (low <= random)) and (word? high)
  padding is (adjustment >= 0) and (adjustment < 8192)
  valid is (one-name? (filename, copy filename)) and (random-bytes? (copy entropy))
  words is stack-vector-words ((args, filename), (copy arguments, copy environment))
  empty : List (Int, List Int) is Empty
  hardware is empty append (random, copy entropy) append (platform, name)
  vectors is hardware append (args, copy arguments) append (env, copy environment)
  data is vectors append (filename, copy filename)
  locations is Some (random, filename, platform)
  report is (machine is copy machine, task is copy task, payloads is locations)
  within and (padding and valid)
    false then NoImageStack
    true then with-words ((low, random, words, data), saved-image-auxv (image, (owner, report)))

stack-bytes is fn (
  (identity : (Int, Int), position : Int, words : List Int, bytes : List Int, payloads : List (Int, List Int))
) -> Optional (Int, Int, List Int)
  retain-vector (identity, Some bytes)

pub stack-auxv is fn (stack : ImageStack) -> Optional (Int, Int, List Int)
  stack
    NoImageStack then no-saved-vector ()
    StackImage data then stack-bytes data
