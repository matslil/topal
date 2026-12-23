use language (version is v0.1)
use library policy (version is v0.1)

# TK-LINUX-ELF-SLOT-WORDS-001. Two reads with a shared word, then two
# zero pieces. The observations are independent expected page snapshots.
begin is policy elf-loads private-image-begin
ask is policy elf-loads private-image-next
stage is policy elf-loads private-image-stage
fill is policy elf-loads private-image-zero
confirm is policy elf-loads private-image-confirm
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
prefix is (four concat first) concat (half select-index (0 .. 60))
page is ((four concat first) concat second) concat pair

key is (31, 8, 21, 256)
slot is (31, 8, 21, 0)
request is ask (initial, live)
a is stage ((initial, live), ((ticket is request read, bytes is Some first), (key, blank)))
after-a is confirm ((a, live), (slot, Some (key, (21, 8, 41, 0, 0, 64, false), (256, 128, 4, 5), prefix)))
next is ask (after-a, live)
b is stage ((after-a, live), ((ticket is next read, bytes is Some second), (key, prefix)))
after-b is confirm ((b, live), (slot, Some (key, (22, 8, 41, 0, 64, 58, false), (256, 128, 68, 5), page)))
c is fill ((after-b, live), (key, page))
after-c is confirm ((c, live), (slot, Some (key, (23, 8, 41, 0, 122, 2, true), (256, 128, 126, 5), page)))
d is fill ((after-c, live), ((31, 8, 24, 384), blank))
(words (a, live), words (b, live), words (c, live), words (d, live))
