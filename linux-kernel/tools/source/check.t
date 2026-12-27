#!/usr/bin/env topal
use language (version is v0.1)
use library std (version is v0.1)

# TK-KERNEL-LAYERS-001. Read repository-relative names as data.
# A suffix can identify a candidate. It cannot grant an assembler exception.
starts? is std pattern starts-with?
ends? is std pattern ends-with?
has? is std pattern contains?
backslash is text"\"text

Disposition is Enum (Topal, ReviewAssembly, Reject)

classify is fn (path : String) -> Disposition
  kernel is starts? (path, "linux-kernel/kernel/")
  tool is starts? (path, "linux-kernel/tools/")
  canonical is not ((has? (path, "//")) or ((has? (path, "/.")) or (has? (path, backslash))))
  (kernel or tool) and canonical
    false then Reject
    true then by-suffix path

by-suffix is fn (path : String) -> Disposition
  ends? (path, ".t")
    true then Topal
    false then assembly path

assembly is fn (path : String) -> Disposition
  target is starts? (path, "linux-kernel/kernel/arch/x86_64/")
  target and ((ends? (path, ".s")) or (ends? (path, ".S")))
    true then ReviewAssembly
    false then Reject

record-path is fn (
  (count : Int, review : List String, refused : List String), path : String
) -> (Int, List String, List String)
  classify path
    Topal then (count + 1, review, refused)
    ReviewAssembly then (count, review append path, refused)
    Reject then (count, review, refused append path)

SourceReport is Union
  NoSources
  Checked : Int
  Unresolved : (Int, List String, List String)

report is fn ((count : Int, review : List String, refused : List String)) -> SourceReport
  ((entry-count refused) + (entry-count review)) > 0
    true then Unresolved (count, review, refused)
    false then complete count

complete is fn (count : Int) -> SourceReport
  count > 0
    true then Checked count
    false then NoSources

# Give the line reader a short prefix. A path crossing a boundary
# stays in the input until its complete line can be classified.
read-prefix is fn (
  (paths : List String, start : Nat), (input : String, stop : Nat)
) -> (List String, Nat)
  part is input select-index (start .. stop)
  rows is std text lines part
  ends-line? (input, stop)
    true then (paths concat rows, stop)
    false then keep-tail ((paths, start), (rows, stop))

ends-line? is fn (input : String, stop : Nat) -> Boolean
  first (collect (characters (input select-index ((stop - 1) .. stop))))
    Some final then unicode-line-feed-character final
    None then false

# The prefix contains at least one Character. Without a final line
# feed its last row may be partial, even when it ends in a suffix.
keep-tail is fn (
  (paths : List String, start : Nat), (rows : List String, stop : Nat)
) -> (List String, Nat)
  length is entry-count rows
  before is length - 1
  first (rows select-index (before .. length))
    Some tail then (paths concat (rows select-index (0 .. before)), stop - (entry-count tail))
    None then (paths, start)

finish-paths is fn ((paths : List String, start : Nat), input : String) -> List String
  paths concat (std text lines (input select-index (start .. (entry-count input))))

solve is fn (input : String) -> SourceReport
  empty : List String is Empty
  width is Nat 1024
  length is entry-count input
  stops is collect (width iterate ({ i } i + width) take-while ({ i } i < length))
  prefixes is stops fold (empty, Nat 0) { state, stop } read-prefix (state, (input, stop))
  paths is finish-paths (prefixes, input)
  report (paths fold (0, empty, empty) { state, path } record-path (state, path))
