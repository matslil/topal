use language (version is v0.1)

# TK-X64-UTSNAME-001, LK-X64-UNAME-001. The caller supplies the
# already selected guest view. Each payload excludes its terminator.
valid-field? is fn (payload : List Int) -> Boolean
  (entry-count payload) < 65
    false then false
    true then payload fold true { ok, b } ok and ((b > 0) and (b < 256))

slot is fn (payload : List Int) -> List Int
  used : Int is entry-count payload
  padding is collect (used iterate ({ i } i + 1) take-while ({ i } i < 65))
  padding fold payload { bytes, i } bytes append 0

pub encode-utsname is fn (view : Record (sysname : List Int, nodename : List Int, release : List Int, version : List Int, machine : List Int, domainname : List Int)) -> Optional List Int
  absent : Optional List Int is None
  empty : List List Int is Empty
  names is (empty append (view sysname)) append (view nodename)
  build is (names append (view release)) append (view version)
  fields is (build append (view machine)) append (view domainname)
  valid is fields fold true { ok, payload } ok and (valid-field? payload)
  bytes : List Int is Empty
  valid
    false then absent
    true then Some (fields fold bytes { result, payload } result concat (slot payload))

# The private candidate goes only to the transfer owner. A response
# supplies the same immutable view and the original capacity decision.
no-transfer is fn (number : Optional Int) -> Record (candidate : Optional List Int, number : Optional Int)
  absent : Optional List Int is None
  (candidate is absent, number is number)

unconfirmed is fn () -> Record (candidate : Optional List Int, number : Optional Int)
  absent : Optional Int is None
  no-transfer absent

offer is fn (bytes : List Int, size : Int) -> Record (candidate : Optional List Int, number : Optional Int)
  absent : Optional Int is None
  size < (entry-count bytes)
    true then no-transfer (Some (-14))
    false then (candidate is Some bytes, number is absent)

confirm is fn (bytes : List Int, (size : Int, received : List Int)) -> Record (candidate : Optional List Int, number : Optional Int)
  (size >= (entry-count bytes)) and (bytes = received)
    true then no-transfer (Some 0)
    false then unconfirmed ()

delivery is fn (bytes : List Int, (size : Int, receipt : Optional List Int)) -> Record (candidate : Optional List Int, number : Optional Int)
  receipt
    None then offer (bytes, size)
    Some received then confirm (bytes, (size, received))

measured is fn (bytes : List Int, (size : Int, receipt : Optional List Int)) -> Record (candidate : Optional List Int, number : Optional Int)
  (size >= 0) and (size < 18446744073709551616)
    true then delivery (bytes, (size, receipt))
    false then unconfirmed ()

capacity is fn (bytes : List Int, (writable : Optional Int, receipt : Optional List Int)) -> Record (candidate : Optional List Int, number : Optional Int)
  writable
    None then unconfirmed ()
    Some size then measured (bytes, (size, receipt))

pub observe-utsname is fn (view : Record (sysname : List Int, nodename : List Int, release : List Int, version : List Int, machine : List Int, domainname : List Int), request : (Optional Int, Optional List Int)) -> Record (candidate : Optional List Int, number : Optional Int)
  encode-utsname view
    None then unconfirmed ()
    Some bytes then capacity (bytes, request)
