use language (version is v0.1)
use library policy (version is v0.1)

# TK-LINUX-ELF-SLOT-RECEIPT-001. Two reads with a shared word, then two
# zero pieces. Only the storage owner's observations advance this example.
begin is policy elf-loads private-image-begin
ask is policy elf-loads private-image-next
stage is policy elf-loads private-image-stage
fill is policy elf-loads private-image-zero
confirm is policy elf-loads private-image-stored
observe is policy elf-loads observe-slot
inventory is policy elf-loads private-slot-pages
deliver is policy elf-loads private-image-delivery
words is policy elf-loads private-image-words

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
key is (31, 8, 21, 256)
tail-key is (31, 8, 24, 384)
request is ask (initial, live)
a is stage ((initial, live), ((ticket is request read, bytes is Some first), (key, blank)))
no-facts : Optional (Int, Int, Int, Int, Int, Int, Int, Int) is None
no-words : List (Int, Int, Int) is Empty
no-storage : Optional (Int, Int, Int, Int) is None
no-transfer is (no-facts, no-words)
refused is (no-transfer, no-storage)
no-pages : List List Int is Empty
layout : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
segments is layout append (8, 41, 0, 4, 122, 129, 260, 128, 5)

choose is fn ((
  wanted : Boolean,
  prior : (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int)),
  offer : (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
)) -> (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
  wanted
    true then offer
    false then prior

# Recompute only the pure loader state. The first four records are
# piece confirmations. The last two are separate reads at handoff.
advance is fn ((data : List Int, size : Int)) -> ((Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int)), Optional (Int, Int, Int, Int))
  ra is data select-index (0 .. 192)
  rb is data select-index (192 .. 384)
  rc is data select-index (384 .. 576)
  rd is data select-index (576 .. 768)
  prior-a is observe (128, ra)
  prior-b is observe (128, rb)
  after-a is confirm ((a, live), ((21, 8, 41, 0, 0, 64, false), (256, 128, 4, 5), ra))
  next is ask (after-a, live)
  b is stage ((after-a, live), ((ticket is next read, bytes is Some second), (key, prior-a bytes)))
  after-b is confirm ((b, live), ((22, 8, 41, 0, 64, 58, false), (256, 128, 68, 5), rb))
  c is fill ((after-b, live), (key, prior-b bytes))
  after-c is confirm ((c, live), ((23, 8, 41, 0, 122, 2, true), (256, 128, 126, 5), rc))
  d is fill ((after-c, live), (tail-key, blank))
  after-d is confirm ((d, live), ((24, 8, 41, 0, 124, 5, true), (384, 128, 0, 5), rd))
  records is no-pages append (data select-index (768 .. 960)) append (data select-index (960 .. 1152))
  report is (receipt is Some (tail-key, 24, 512, 640), rows is segments, pages is inventory (128, records))
  result is deliver ((after-d, live), report)
  first-read is choose (size = 0, no-transfer, words (a, live))
  second-read is choose (size = 192, first-read, words (b, live))
  tail is choose (size = 384, second-read, words (c, live))
  transfer is choose (size = 576, tail, words (d, live))
  size = 1152
    true then (no-transfer, result storage)
    false then (transfer, no-storage)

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

reply is fn ((bytes : List Int, size : Int, n : Int, count : Int)) -> ((Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int)), Optional (Int, Int, Int, Int))
  (count = 0) and (size >= 0)
    true then advance (bytes, size)
    false then refused

solve is fn (text : String) -> ((Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int)), Optional (Int, Int, Int, Int))
  reply ((collect (characters text)) fold (empty, 0, 0, 0) { state, c } digit-step (state, c))
