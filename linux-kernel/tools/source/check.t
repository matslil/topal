#!/usr/bin/env topal
use language (version is v0.1)
use library std (version is v0.1)

# TK-KERNEL-LAYERS-001. Read repository-relative names as data.
# A suffix can identify a candidate. It cannot grant an assembler exception.
starts? is std pattern starts-with?
ends? is std pattern ends-with?
has? is std pattern contains?

Disposition is Enum (Topal, ReviewAssembly, Reject)

classify is fn (path : String) -> Disposition
  kernel is starts? (path, "linux-kernel/kernel/")
  tool is starts? (path, "linux-kernel/tools/")
  canonical is not ((has? (path, "//")) or ((has? (path, "/.")) or (has? (path, "\\"))))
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

solve is fn (input : String) -> SourceReport
  empty : List String is Empty
  paths is std text lines input
  report (paths fold (0, empty, empty) { state, path } record-path (state, path))
