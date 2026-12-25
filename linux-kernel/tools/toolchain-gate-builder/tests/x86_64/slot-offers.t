use language (version is v0.1)
use library policy (version is v0.1)

# TK-LINUX-ELF-SLOT-RECEIPT-001. Two reads with a shared word, then two
# zero pieces. Only the storage owner's observations advance this example.
begin is policy elf-loads private-image-begin
ask is policy elf-loads private-image-read
backing is policy elf-loads private-image-backing
stage is policy elf-loads image-write-begin
confirm is policy elf-loads image-write-finish
transfer is policy elf-loads image-write-transfer
inventory is policy elf-loads private-image-inventory
deliver is policy elf-loads private-image-receive

no-rows : List (Int, Int, Int, Int, Int, Int, Int) is Empty
no-files : List (Int, Int, Int) is Empty
unused : List (Int, Int) is Empty
no-peer : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)) is None
no-offer : Optional (Int, Int, Int) is None
rows is no-rows append (0, 5, 4, 4, 122, 129, 128)
main is Some (8, 41, 32768, 3, 12, 64, 1, rows)
files is no-files append (8, 41, 32768)
order is unused append (8, 41)
inputs is (order is order, main is main, interpreter is no-peer, versions is files)
space is (main is Some (8, 41, 256), interpreter is no-offer, page is 128, minimum is 128, ceiling is 768, occupied is unused, low is 512, high is 640)
reserved is policy elf-loads reserve-program (inputs, space)
source is (31, 7, 42, 42, 5, 2024544)
live is (running is Some source, successor is Some (31, 8), files is files)
empty : List Int is Empty
arg is empty append 120 append 0
env is empty append 75 append 61 append 65 append 0
name is empty append 47 append 98 append 105 append 110 append 47 append 100 append 101 append 109 append 111 append 0
copied is (selection is Some (source, 8, 41, 32768), arguments is arg, environment is env, filename is name)
initial is begin ((reserved, copied), (live, 21, 25, 64, 2))

pair is empty append 0 append 0
four is pair concat pair
eight is four concat four
sixteen is eight concat eight
half is (sixteen concat sixteen) concat (sixteen concat sixteen)
blank is half concat half
left is empty append 97 append 98 append 99 append 100 append 101 append 102 append 103 append 104
right is empty append 107 append 108 append 109 append 110 append 111 append 112 append 113 append 114
block is (left concat left) concat (left concat left)
first is block concat block
second is (((right concat right) concat (right concat right)) concat ((right concat right) concat right)) append 115 append 116
file is four concat first concat second
tail-key is (31, 8, 24, 384)
no-facts : Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)) is None
no-words : List (Int, Int, Int) is Empty
no-storage : Optional (Int, Int, Int, Int) is None
no-transfer is (no-facts, no-words)
no-request : Optional ((Int, Int, Int, Int), Int) is None
refused is ((no-transfer, no-storage), no-request)
no-pages : List List Int is Empty
layout : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
segments is layout append (8, 41, 0, 4, 122, 129, 260, 128, 5)

# Answer requests from the synthetic file. Only a fresh page
# starts blank. A continuation needs the complete prior receipt.
no-data : Optional List Int is None
read-file is fn (
  versions : List (Int, Int, Int),
  (ticket : Int, object : Int, description : Int, offset : Int, count : Int)
) -> Optional List Int
  current is (versions = files) and ((object = 8) and (description = 41))
  current and ((offset >= 4) and ((offset + count) <= (entry-count file)))
    true then Some (file select-index (offset .. (offset + count)))
    false then no-data

file-answer is fn (request : Record (files : List (Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int))) -> Optional List Int
  request ticket
    None then no-data
    Some fields then read-file (request files, fields)

page-data is fn ((width : Int, previous : Int), prior : List Int) -> List Int
  (previous = 0) and (width = (entry-count blank))
    true then blank
    false then prior

prepare is fn (
  (key : (Int, Int, Int, Int), width : Int, previous : Int), prior : List Int
) -> ((Int, Int, Int, Int), List Int)
  (key, page-data ((width, previous), prior))

storage is fn (
  page : Optional ((Int, Int, Int, Int), Int, Int), prior : List Int
) -> ((Int, Int, Int, Int), List Int)
  page
    None then ((0, 0, 0, 0), empty)
    Some fields then prepare (fields, prior)

response : Function is { request, (key, data) } ((ticket is request ticket, bytes is file-answer request), key, data)
next-write : Function is { image, prior } stage ((image, live), response (ask (image, live), storage (backing (image, live), prior)))

# TK-LINUX-ELF-IMAGE-INVENTORY-001. Let the loader decide when to
# switch from confirming writes to collecting fresh observations.
route is fn (
  request : Optional ((Int, Int, Int, Int), Int), record : List Int
) -> Record (writes : List List Int, pages : List List Int)
  request
    None then (writes is no-pages append record, pages is no-pages)
    Some fields then (writes is no-pages, pages is no-pages append record)

acknowledge : Function is { (image, prior), item } (confirm (next-write (image, prior), (live, item)), item)
observe : Function is { (held, records), piece } ((piece writes) fold held acknowledge, records concat (piece pages))
unpack : Function is { ((image, prior), records) } (image is image, prior is prior, records is records)
advance is fn ((data : List Int, size : Int)) -> (((Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int)), Optional (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int), Int))
  starts is collect (0 iterate ({ i } i + 192) take-while ({ i } i < size))
  collected is starts fold ((initial, empty), no-pages) { seen, i } observe (seen, route (inventory ((unpack seen) image, live), data select-index (i .. (i + 192))))
  state is unpack collected
  pending is next-write (state image, state prior)
  report is (receipt is Some (tail-key, 24, 512, 640), rows is segments, records is state records)
  result is deliver ((state image, live), report)
  empty? (state records)
    true then ((transfer (pending, live), no-storage), inventory (state image, live))
    false then ((no-transfer, result storage), no-request)

# The interpreter's application input is text. Each byte occupies
# three decimal digits. Reject incomplete groups and values above 255.
add-byte is fn ((bytes : List Int, size : Int, value : Int)) -> (List Int, Int, Int, Int)
  (value <= 255) and ((size >= 0) and (size < 1152))
    true then (bytes append value, size + 1, 0, 0)
    false then (bytes, -1, 0, 0)

add-digit is fn ((bytes : List Int, size : Int, n : Int, count : Int)) -> (List Int, Int, Int, Int)
  count = 2
    true then add-byte (bytes, size, n)
    false then (bytes, size, n, count + 1)

digit-step is fn ((bytes : List Int, size : Int, n : Int, count : Int), c : Character) -> (List Int, Int, Int, Int)
  ascii-decimal-digit c
    None then (bytes, -1, 0, 0)
    Some value then add-digit (bytes, size, n * 10 + value, count)

reply is fn ((bytes : List Int, size : Int, n : Int, count : Int)) -> (((Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int)), Optional (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int), Int))
  (count = 0) and ((size >= 0) and ((size % 192) = 0))
    true then advance (bytes, size)
    false then refused

solve is fn (text : String) -> (((Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int)), Optional (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int), Int))
  reply ((collect (characters text)) fold (empty, 0, 0, 0) { state, c } digit-step (state, c))
