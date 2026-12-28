use language (version is v0.1)

# TK-VFS-NAMESPACE-001. A row is (object, parent, component, directory,
# delegated, size, permissions). Objects are positive, never handles.
pub Namespace is Union
  Tree : (Int, Int, List (Int, Int, List Int, Boolean, Boolean, Int, Int))
  InvalidTree

pub NameResult is Union
  LocalObject : Int
  ExternalDirectory : Int
  ExternalPath : (Int, List Int)
  MissingName
  InvalidBase
  NotDirectory
  ComponentTooLong
  InvalidNameBytes
  UnavailableTree
  FinalLink : (Int, List Int, List Int)
  LinkLimit

dot-name is fn (parent : Boolean) -> List Int
  empty : List Int is Empty
  dot is empty append 46
  parent
    true then dot append 46
    false then dot

component-ok? is fn (name : List Int, limit : Int) -> Boolean
  ordinary is (not (name = (dot-name false))) and (not (name = (dot-name true)))
  fits is (not (empty? name)) and ((entry-count name) <= limit)
  bytes is name fold true { ok, b } ok and (((b > 0) and (b <= 255)) and (not (b = 47)))
  ordinary and (fits and bytes)

# Only earlier local directories can supply a parent. This excludes cycles.
place-ok? is fn ((previous : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int), (id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean)) -> Boolean
  local is previous fold false { found, (i, p, n, d, x, s, m) } found or ((i = parent) and (d and (not x)))
  collision is previous fold false { found, (i, p, n, d, x, s, m) } found or ((i = id) or ((p = parent) and (n = name)))
  empty? previous
    true then ((id = parent) and (empty? name)) and (directory and (not external))
    false then local and ((not collision) and (component-ok? (name, limit)))

admit-row is fn ((previous : List (Int, Int, List Int, Boolean, Boolean, Int, Int), valid : Boolean, limit : Int), (id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int)) -> (List (Int, Int, List Int, Boolean, Boolean, Int, Int), Boolean)
  placed is place-ok? ((previous, limit), (id, parent, name, directory, external))
  kind is ((not directory) or (size = 0)) and (directory or (not external))
  values is ((id > 0) and (size >= 0)) and ((mode >= 0) and (mode < 4096))
  next is previous append (id, parent, name, directory, external, size, mode)
  (next, (valid and placed) and (kind and values))

admitted is fn ((rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), valid : Boolean), limit : Int) -> Namespace
  rows
    Empty then InvalidTree
    Entry (item, rest) then use-root (item, (rows, limit, valid))

use-root is fn ((id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int), (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, valid : Boolean)) -> Namespace
  valid and (limit > 0)
    true then Tree (id, limit, rows)
    false then InvalidTree

pub namespace-tree is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int) -> Namespace
  empty : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
  checked is rows fold (empty, true) { (previous, valid), item } admit-row ((previous, valid, limit), item)
  admitted (checked, limit)

# A missing input cannot publish even the successfully prepared prefix.
pub namespace-candidate is fn (candidate : Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int) -> Namespace
  candidate
    None then InvalidTree
    Some rows then namespace-tree (rows, limit)

object-row is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), id : Int) -> Optional (Int, Int, List Int, Boolean, Boolean, Int, Int)
  matches is rows select { (i, p, n, d, x, s, m) } i = id
  first matches

location is fn ((id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int)) -> NameResult
  external
    true then ExternalDirectory id
    false then LocalObject id

by-object is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), id : Int) -> NameResult
  object-row (rows, id)
    Some row then location row
    None then InvalidBase

observe-object is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)), object : Optional Int) -> NameResult
  object
    Some id then by-object (rows, id)
    None then InvalidBase

# Supply an already resolved descriptor or cwd identity for observation.
pub namespace-object is fn (tree : Namespace, object : Optional Int) -> NameResult
  tree
    InvalidTree then UnavailableTree
    Tree data then observe-object (data, object)

find-local-child is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), (owner : Int, key : List Int)) -> NameResult
  matches is rows select { (i, p, n, d, x, s, m) } (p = owner) and (n = key)
  first matches
    Some row then location row
    None then MissingName

find-child is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), (owner : Int, key : List Int, external : Boolean)) -> NameResult
  external
    true then ExternalPath (owner, key)
    false then find-local-child (rows, (owner, key))

nonempty-name is fn ((rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), key : List Int), (id : Int, parent : Int, external : Boolean)) -> NameResult
  key = (dot-name true)
    true then by-object (rows, parent)
    false then find-child (rows, (id, key, external))

resolve-key is fn ((rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), key : List Int), (id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int)) -> NameResult
  (empty? key) or (key = (dot-name false))
    true then location (id, parent, name, directory, external, size, mode)
    false then nonempty-name ((rows, key), (id, parent, external))

# Reading always holds a directory. Stopped preserves the first error
# or hands the untouched remaining path to the owner of a delegated name.
Walk is Union
  Reading : (Int, List Int)
  Stopped : NameResult

enter-directory is fn ((id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int)) -> Walk
  empty : List Int is Empty
  directory
    true then Reading (id, empty)
    false then Stopped NotDirectory

enter-object is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), id : Int) -> Walk
  object-row (rows, id)
    Some row then enter-directory row
    None then Stopped InvalidBase

start-relative is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), base : Optional Int) -> Walk
  base
    None then Stopped InvalidBase
    Some id then enter-object (rows, id)

start-walk is fn ((rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), root-id : Int), (base : Optional Int, first-byte : Int)) -> Walk
  first-byte = 47
    true then enter-object (rows, root-id)
    false then start-relative (rows, base)

finish-key is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), (id : Int, key : List Int)) -> NameResult
  object-row (rows, id)
    Some row then resolve-key ((rows, key), row)
    None then InvalidBase

forward-byte is fn ((id : Int, suffix : List Int), byte : Int) -> Walk
  Stopped (ExternalPath (id, suffix append byte))

keep-result is fn (result : NameResult, byte : Int) -> Walk
  result
    ExternalPath data then forward-byte (data, byte)
    otherwise Stopped result

separator is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), result : NameResult) -> Walk
  result
    LocalObject id then enter-object (rows, id)
    ExternalDirectory id then enter-object (rows, id)
    otherwise keep-result (result, 47)

extend-key is fn ((id : Int, key : List Int), (byte : Int, limit : Int)) -> Walk
  (entry-count key) < limit
    true then Reading (id, key append byte)
    false then Stopped ComponentTooLong

read-byte is fn ((rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, byte : Int), key : (Int, List Int)) -> Walk
  byte = 47
    true then separator (rows, finish-key (rows, key))
    false then extend-key (key, (byte, limit))

walk-byte is fn (walk : Walk, (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, byte : Int)) -> Walk
  walk
    Reading key then read-byte ((rows, limit, byte), key)
    Stopped result then keep-result (result, byte)

walk-from is fn ((rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, bytes : List Int), initial : Walk) -> NameResult
  final is bytes fold initial { state, b } walk-byte (state, (rows, limit, b))
  final
    Reading key then finish-key (rows, key)
    Stopped result then result

walk-name is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)), (base : Optional Int, bytes : List Int)) -> NameResult
  bytes
    Empty then MissingName
    Entry (b, rest) then walk-from ((rows, limit, bytes), start-walk ((rows, root-id), (base, b)))

valid-name-bytes? is fn (bytes : List Int) -> Boolean
  bytes fold true { ok, b } ok and ((b > 0) and (b <= 255))

walk-copied is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)), (base : Optional Int, bytes : List Int)) -> NameResult
  valid-name-bytes? bytes
    true then walk-name ((root-id, limit, rows), (base, bytes))
    false then InvalidNameBytes

pub namespace-lookup is fn (tree : Namespace, input : (Optional Int, List Int)) -> NameResult
  tree
    InvalidTree then UnavailableTree
    Tree data then walk-copied (data, input)

# Observe only objects in this local view. The caller retains the original
# NameResult to distinguish delegation and lookup errors from a local file.
local-row is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), result : NameResult) -> Optional (Int, Int, List Int, Boolean, Boolean, Int, Int)
  absent : Optional (Int, Int, List Int, Boolean, Boolean, Int, Int) is None
  result
    LocalObject id then object-row (rows, id)
    otherwise absent

children-of is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), owner : Int) -> List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  rows select { (i, p, n, d, x, s, m) } (p = owner) and (not (i = owner))

link-count is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), (owner : Int, directory : Boolean)) -> Int
  subdirs is (children-of (rows, owner)) select { (i, p, n, d, x, s, m) } d
  directory
    true then 2 + (entry-count subdirs)
    false then 1

facts is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), (id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int)) -> Optional (Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Boolean, Int, Int, Int) is None
  external
    true then absent
    false then Some (id, directory, size, mode, link-count (rows, (id, directory)))

metadata is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)), result : NameResult) -> Optional (Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Boolean, Int, Int, Int) is None
  local-row (rows, result)
    None then absent
    Some row then facts (rows, row)

pub namespace-metadata is fn (tree : Namespace, result : NameResult) -> Optional (Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Boolean, Int, Int, Int) is None
  tree
    InvalidTree then absent
    Tree data then metadata (data, result)

direct-children is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), (id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int)) -> Optional (Int, Int, List (Int, Boolean, List Int))
  absent : Optional (Int, Int, List (Int, Boolean, List Int)) is None
  empty : List (Int, Boolean, List Int) is Empty
  children is children-of (rows, id)
  visible is children fold empty { result, (i, p, n, d, x, s, m) } result append (i, d, n)
  directory and (not external)
    true then Some (id, parent, visible)
    false then absent

listing is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)), result : NameResult) -> Optional (Int, Int, List (Int, Boolean, List Int))
  absent : Optional (Int, Int, List (Int, Boolean, List Int)) is None
  local-row (rows, result)
    None then absent
    Some row then direct-children (rows, row)

pub namespace-children is fn (tree : Namespace, result : NameResult) -> Optional (Int, Int, List (Int, Boolean, List Int))
  absent : Optional (Int, Int, List (Int, Boolean, List Int)) is None
  tree
    InvalidTree then absent
    Tree data then listing (data, result)

# TK-VFS-DIRECTORY-LINK-001. Keep the table, delegated owner, component,
# directory target and original absolute text in the same snapshot.
pub LinkView is Union
  WithoutLink : Namespace
  DirectoryLink : (Int, Int, List (Int, Int, List Int, Boolean, Boolean, Int, Int), (Int, List Int, Int, List Int))
  InvalidLinkView

matches-owner? is fn (result : NameResult, owner : Int) -> Boolean
  result
    ExternalDirectory id then id = owner
    otherwise false

matches-directory? is fn ((id : Int, directory : Boolean, size : Int, mode : Int, links : Int), target : Int) -> Boolean
  directory and (target = id)

target-directory? is fn (tree : Namespace, (target : Int, path : List Int)) -> Boolean
  absent : Optional Int is None
  namespace-metadata (tree, namespace-lookup (tree, (absent, path)))
    Some facts then matches-directory? (facts, target)
    None then false

bind-link is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)), (owner : Int, parent : List Int, key : List Int, target : Int, text : List Int)) -> LinkView
  absent : Optional Int is None
  tree is Tree (root-id, limit, rows)
  parent-ok is matches-owner? (namespace-lookup (tree, (absent, parent)), owner)
  target-ok is target-directory? (tree, (target, text))
  parent-ok and (target-ok and (component-ok? (key, limit)))
    true then DirectoryLink (root-id, limit, rows, (owner, key, target, text))
    false then InvalidLinkView

bind-view is fn (data : (Int, Int, List (Int, Int, List Int, Boolean, Boolean, Int, Int)), binding : Optional (Int, List Int, List Int, Int, List Int)) -> LinkView
  binding
    None then WithoutLink (Tree data)
    Some link then bind-link (data, link)

pub namespace-link-view is fn (tree : Namespace, binding : Optional (Int, List Int, List Int, Int, List Int)) -> LinkView
  tree
    InvalidTree then InvalidLinkView
    Tree data then bind-view (data, binding)

pub LinkResolution is Union
  ResolvedName : (NameResult, Int)

LinkProgress is Union
  Tracking : (Walk, Int)

# Only a newly completed component may select the pinned link. A
# previously handed-off suffix is opaque, even when it ends in this name.
link-action is fn ((owner : Int, key : List Int, target : Int, text : List Int), (follow : Boolean, remaining : Int)) -> LinkResolution
  follow
    false then ResolvedName (FinalLink (owner, key, text), remaining)
    true then expand-link (target, remaining)

expand-link is fn (target : Int, remaining : Int) -> LinkResolution
  remaining > 0
    true then ResolvedName (LocalObject target, remaining - 1)
    false then ResolvedName (LinkLimit, 0)

delegated-name is fn ((owner : Int, key : List Int, target : Int, text : List Int), (follow : Boolean, remaining : Int, pair : (Int, List Int))) -> LinkResolution
  pair = (owner, key)
    true then link-action ((owner, key, target, text), (follow, remaining))
    false then ResolvedName (ExternalPath pair, remaining)

linked-component is fn (result : NameResult, (link : (Int, List Int, Int, List Int), follow : Boolean, remaining : Int)) -> LinkResolution
  result
    ExternalPath pair then delegated-name (link, (follow, remaining, pair))
    otherwise ResolvedName (result, remaining)

continue-name is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), (result : NameResult, remaining : Int)) -> LinkProgress
  Tracking (separator (rows, result), remaining)

continue-linked is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), resolution : LinkResolution) -> LinkProgress
  resolution
    ResolvedName pair then continue-name (rows, pair)

linked-byte is fn ((rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, link : (Int, List Int, Int, List Int)), (key : (Int, List Int), remaining : Int, byte : Int)) -> LinkProgress
  byte = 47
    true then continue-linked (rows, linked-component (finish-key (rows, key), (link, true, remaining)))
    false then Tracking (extend-key (key, (byte, limit)), remaining)

step-tracked is fn ((walk : Walk, remaining : Int), (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, link : (Int, List Int, Int, List Int), byte : Int)) -> LinkProgress
  walk
    Reading key then linked-byte ((rows, limit, link), (key, remaining, byte))
    Stopped result then Tracking (keep-result (result, byte), remaining)

linked-step is fn (state : LinkProgress, input : (List (Int, Int, List Int, Boolean, Boolean, Int, Int), Int, (Int, List Int, Int, List Int), Int)) -> LinkProgress
  state
    Tracking pair then step-tracked (pair, input)

linked-final is fn ((walk : Walk, remaining : Int), (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), link : (Int, List Int, Int, List Int), follow : Boolean)) -> LinkResolution
  walk
    Reading key then linked-component (finish-key (rows, key), (link, follow, remaining))
    Stopped result then ResolvedName (result, remaining)

linked-start is fn ((rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), root-id : Int), (base : Optional Int, bytes : List Int)) -> Walk
  bytes
    Empty then Stopped MissingName
    Entry (b, rest) then start-walk ((rows, root-id), (base, b))

checked-start is fn ((rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), root-id : Int), (base : Optional Int, bytes : List Int)) -> Walk
  valid-name-bytes? bytes
    false then Stopped InvalidNameBytes
    true then linked-start ((rows, root-id), (base, bytes))

linked-path is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), link : (Int, List Int, Int, List Int)), (base : Optional Int, bytes : List Int, follow : Boolean, remaining : Int)) -> LinkResolution
  initial is checked-start ((rows, root-id), (base, bytes))
  final is bytes fold (Tracking (initial, remaining)) { state, b } linked-step (state, (rows, limit, link, b))
  final
    Tracking pair then linked-final (pair, (rows, link, follow))

walk-view is fn ((view : LinkView, follow : Boolean, remaining : Int), (base : Optional Int, bytes : List Int)) -> LinkResolution
  view
    InvalidLinkView then ResolvedName (UnavailableTree, remaining)
    WithoutLink tree then ResolvedName (namespace-lookup (tree, (base, bytes)), remaining)
    DirectoryLink data then linked-path (data, (base, bytes, follow, remaining))

start-linked is fn ((view : LinkView, input : (Optional Int, List Int)), (follow : Boolean, remaining : Int)) -> LinkResolution
  remaining < 0
    true then ResolvedName (UnavailableTree, 0)
    false then walk-view ((view, follow, remaining), input)

pub namespace-lookup-linked is fn (view : LinkView, (input : (Optional Int, List Int), options : (Boolean, Int))) -> LinkResolution
  start-linked ((view, input), options)

resolved-name is fn ((result : NameResult, remaining : Int)) -> NameResult
  result

pub namespace-link-result is fn (resolution : LinkResolution) -> NameResult
  resolution
    ResolvedName pair then resolved-name pair

# TK-VFS-DIRECTORY-LINK-001. A read observes the final link itself.
# Return the exact lookup for an error or a handoff to another owner.
pub LinkRead is Union
  InvalidLinkCapacity
  IncompleteLinkName
  OverlongLinkName
  UnverifiedLink
  NotSymbolic
  LinkReadLookup : LinkResolution
  DelegatedLinkRead : (Namespace, (Int, List Int, Int, Int))
  LinkSource : (Int, List Int, List Int)

link-prefix is fn ((owner : Int, key : List Int, text : List Int), capacity : Int) -> LinkRead
  capacity < (entry-count text)
    true then LinkSource (owner, key, text select-index (0 .. capacity))
    false then LinkSource (owner, key, text)

delegate-link is fn ((view : LinkView, remaining : Int, capacity : Int), (owner : Int, suffix : List Int)) -> LinkRead
  DelegatedLinkRead (view-tree view, (owner, suffix, remaining, capacity))

select-link-source is fn ((result : NameResult, remaining : Int), (view : LinkView, capacity : Int)) -> LinkRead
  result
    FinalLink link then link-prefix (link, capacity)
    ExternalPath pair then delegate-link ((view, remaining, capacity), pair)
    LocalObject id then NotSymbolic
    ExternalDirectory id then NotSymbolic
    otherwise LinkReadLookup (ResolvedName (result, remaining))

resolve-link-read is fn (resolution : LinkResolution, (view : LinkView, capacity : Int)) -> LinkRead
  resolution
    ResolvedName pair then select-link-source (pair, (view, capacity))

pub namespace-readlink is fn ((view : LinkView, input : (Optional Int, List Int)), (capacity : Int, remaining : Int)) -> LinkRead
  capacity <= 0
    true then InvalidLinkCapacity
    false then resolve-link-read (start-linked ((view, input), (false, remaining)), (view, capacity))

checked-link-source is fn ((owner : Int, key : List Int, bytes : List Int), access : (Int, List Int, Boolean)) -> Optional List Int
  absent : Optional List Int is None
  access = (owner, key, true)
    true then Some bytes
    false then absent

authorize-link-source is fn (source : (Int, List Int, List Int), access : Optional (Int, List Int, Boolean)) -> Optional List Int
  absent : Optional List Int is None
  access
    None then absent
    Some decision then checked-link-source (source, decision)

pub namespace-link-payload is fn (request : LinkRead, access : Optional (Int, List Int, Boolean)) -> Optional List Int
  absent : Optional List Int is None
  request
    LinkSource source then authorize-link-source (source, access)
    otherwise absent

link-receipt is fn (expected : List Int, delivered : List Int) -> Optional Int
  absent : Optional Int is None
  length : Int is entry-count expected
  (length > 0) and (delivered = expected)
    true then Some length
    false then absent

confirm-link-bytes is fn (expected : List Int, receipt : Optional List Int) -> Optional Int
  absent : Optional Int is None
  receipt
    None then absent
    Some bytes then link-receipt (expected, bytes)

pub namespace-link-count is fn (request : LinkRead, (access : Optional (Int, List Int, Boolean), receipt : Optional List Int)) -> Optional Int
  absent : Optional Int is None
  namespace-link-payload (request, access)
    None then absent
    Some expected then confirm-link-bytes (expected, receipt)

# TK-VFS-CWD-001. A working directory retains both the object identity
# and the admitted tree. Only the process owner keeps the next state.
pub WorkingDirectory is Union
  AtDirectory : (Namespace, Int)
  NoDirectory

pub DirectoryChange is Union
  Selection : (WorkingDirectory, NameResult)

initial-directory is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int))) -> WorkingDirectory
  AtDirectory (Tree (root-id, limit, rows), root-id)

pub cwd-root is fn (tree : Namespace) -> WorkingDirectory
  tree
    InvalidTree then NoDirectory
    Tree data then initial-directory data

lookup-here is fn ((tree : Namespace, current : Int), path : List Int) -> NameResult
  namespace-lookup (tree, (Some current, path))

pub cwd-lookup is fn (state : WorkingDirectory, path : List Int) -> NameResult
  state
    NoDirectory then UnavailableTree
    AtDirectory data then lookup-here (data, path)

select-directory is fn ((tree : Namespace, current : Int), (id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int)) -> DirectoryChange
  directory
    true then Selection (AtDirectory (tree, id), location (id, parent, name, directory, external, size, mode))
    false then Selection (AtDirectory (tree, current), NotDirectory)

select-object is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)), (current : Int, id : Int)) -> DirectoryChange
  state is (Tree (root-id, limit, rows), current)
  object-row (rows, id)
    Some row then select-directory (state, row)
    None then Selection (AtDirectory state, InvalidBase)

choose-object is fn ((tree : Namespace, current : Int), id : Int) -> DirectoryChange
  tree
    InvalidTree then Selection (NoDirectory, UnavailableTree)
    Tree data then select-object (data, (current, id))

choose-name is fn ((tree : Namespace, current : Int), found : NameResult) -> DirectoryChange
  state is (tree, current)
  found
    LocalObject id then choose-object (state, id)
    ExternalDirectory id then choose-object (state, id)
    otherwise Selection (AtDirectory state, found)

pub cwd-change is fn (state : WorkingDirectory, path : List Int) -> DirectoryChange
  state
    NoDirectory then Selection (state, UnavailableTree)
    AtDirectory data then choose-name (data, lookup-here (data, path))

# The caller has already checked the live reference in this snapshot.
change-resolved is fn ((tree : Namespace, current : Int), object : Optional Int) -> DirectoryChange
  object
    None then Selection (AtDirectory (tree, current), InvalidBase)
    Some id then choose-object ((tree, current), id)

pub cwd-resolved is fn (state : WorkingDirectory, object : Optional Int) -> DirectoryChange
  state
    NoDirectory then Selection (state, UnavailableTree)
    AtDirectory data then change-resolved (data, object)

selected is fn ((state : WorkingDirectory, result : NameResult)) -> WorkingDirectory
  state

selection-result is fn ((state : WorkingDirectory, result : NameResult)) -> NameResult
  result

pub cwd-state is fn (change : DirectoryChange) -> WorkingDirectory
  change
    Selection pair then selected pair

pub cwd-result is fn (change : DirectoryChange) -> NameResult
  change
    Selection pair then selection-result pair

# Visit children before parents. Only a matching directory extends the path.
prepend-parent is fn ((wanted : Int, suffix : List Int), (id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int)) -> (Int, List Int)
  ((wanted = id) and directory) and (not (parent = id))
    true then (parent, (name concat suffix) prepend 47)
    false then (wanted, suffix)

root-or-path is fn (suffix : List Int) -> List Int
  empty? suffix
    true then suffix append 47
    false then suffix

absolute-name is fn (root-id : Int, (wanted : Int, suffix : List Int)) -> Optional List Int
  missing : Optional List Int is None
  root-id = wanted
    true then Some (root-or-path suffix)
    false then missing

parent-path is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)), start : (Int, List Int)) -> Optional List Int
  none : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
  backwards is rows fold none { result, row } result prepend row
  path is backwards fold start { state, row } prepend-parent (state, row)
  absolute-name (root-id, path)

walk-parents is fn (data : (Int, Int, List (Int, Int, List Int, Boolean, Boolean, Int, Int)), current : Int) -> Optional List Int
  empty : List Int is Empty
  parent-path (data, (current, empty))

name-here is fn ((tree : Namespace, current : Int)) -> Optional List Int
  missing : Optional List Int is None
  tree
    InvalidTree then missing
    Tree data then walk-parents (data, current)

pub cwd-name is fn (state : WorkingDirectory) -> Optional List Int
  missing : Optional List Int is None
  state
    NoDirectory then missing
    AtDirectory data then name-here data

# TK-VFS-OPEN-001. The input is a synthetic readable prefix. Its end
# before the bound represents a missing next byte. No address is involved.
pub CopiedPath is Union
  PathBytes : List Int
  EmptyPath
  IncompletePath
  PathTooLong
  InvalidPathInput

copy-byte is fn ((length : Int, terminated : Boolean, valid : Boolean), byte : Int) -> (Int, Boolean, Boolean)
  terminated or (not valid)
    true then (length, terminated, valid)
    false then consume-byte (length, byte)

consume-byte is fn (length : Int, byte : Int) -> (Int, Boolean, Boolean)
  byte = 0
    true then (length, true, true)
    false then (length + 1, false, (byte > 0) and (byte <= 255))

copy-terminated is fn (prefix : List Int, length : Int) -> CopiedPath
  length = 0
    true then EmptyPath
    false then PathBytes (prefix select-index (0 .. length))

copy-ended is fn (length : Int, limit : Int) -> CopiedPath
  length = limit
    true then PathTooLong
    false then IncompletePath

copy-result is fn ((prefix : List Int, limit : Int), (length : Int, terminated : Boolean, valid : Boolean)) -> CopiedPath
  valid
    false then InvalidPathInput
    true then copy-valid ((prefix, limit), (length, terminated))

copy-valid is fn ((prefix : List Int, limit : Int), (length : Int, terminated : Boolean)) -> CopiedPath
  terminated
    true then copy-terminated (prefix, length)
    false then copy-ended (length, limit)

copy-prefix is fn (prefix : List Int, limit : Int) -> CopiedPath
  zero : Int is 0
  final is prefix fold (zero, false, true) { state, b } copy-byte (state, b)
  copy-result ((prefix, limit), final)

pub namespace-copy is fn (bytes : List Int, limit : Int) -> CopiedPath
  limit
    <= 0 then InvalidPathInput
    otherwise copy-prefix (bytes select-index (0 .. limit), limit)

pub namespace-copied? is fn (path : CopiedPath) -> Boolean
  path
    PathBytes bytes then true
    otherwise false

# TK-X64-EXEC-LOOKUP-001. Stop after copying a name. The owner
# checks whether it may proceed before any directory search.
pub namespace-program-name is fn (
  prefix : Optional List Int,
  settings : Record (limit : Int, inaccessible : Int, missing : Int, too-long : Int)
) -> Record (name : Optional List Int, error : Optional Int)
  unknown-name : Optional List Int is None
  unknown-error : Optional Int is None
  report is (name is unknown-name, error is unknown-error)
  prefix
    None then report
    Some bytes then program-prefix ((bytes, settings), report)

program-prefix is fn (
  (bytes : List Int, settings : Record (limit : Int, inaccessible : Int, missing : Int, too-long : Int)),
  report : Record (name : Optional List Int, error : Optional Int)
) -> Record (name : Optional List Int, error : Optional Int)
  namespace-copy (bytes, settings limit)
    PathBytes value then report with (name is Some value)
    EmptyPath then report with (error is Some (settings missing))
    IncompletePath then report with (error is Some (settings inaccessible))
    PathTooLong then report with (error is Some (settings too-long))
    InvalidPathInput then report

# TK-LINUX-EXEC-NAME-001. An exact spelling selects a local file.
# Retain its identity and copied name together. Invalid observations
# cannot be reported as application errors.
pub ExecName is Union
  UnknownExecName
  UnreadableExecName
  LongExecName
  UnsupportedExecName
  ExecMember : (Int, Int, List Int)

exec-file is fn (name : List Int, (object : Int, directory : Boolean, size : Int, mode : Int, links : Int)) -> ExecName
  (not directory) and (size > 0)
    true then ExecMember (object, size, name)
    false then UnknownExecName

exec-local is fn (tree : Namespace, name : List Int) -> ExecName
  absent : Optional Int is None
  found is namespace-lookup (tree, (absent, name))
  namespace-metadata (tree, found)
    None then UnknownExecName
    Some row then exec-file (name, row)

exec-spelling is fn ((tree : Namespace, expected : List Int), bytes : List Int) -> ExecName
  bytes = expected
    true then exec-local (tree, bytes)
    false then UnsupportedExecName

exec-copied is fn ((tree : Namespace, expected : List Int), path : CopiedPath) -> ExecName
  path
    PathBytes bytes then exec-spelling ((tree, expected), bytes)
    EmptyPath then UnsupportedExecName
    IncompletePath then UnreadableExecName
    PathTooLong then LongExecName
    InvalidPathInput then UnknownExecName

exec-prefix is fn ((tree : Namespace, prefix : List Int), (expected : List Int, limit : Int)) -> ExecName
  complete is ((entry-count expected) > 0) and ((entry-count expected) < limit)
  (complete and (valid-name-bytes? expected)) and (not (relative-name? expected))
    false then UnknownExecName
    true then exec-copied ((tree, expected), namespace-copy (prefix, limit))

pub namespace-exec-name is fn ((tree : Namespace, binding : (List Int, Int)), prefix : Optional List Int) -> ExecName
  prefix
    None then UnknownExecName
    Some bytes then exec-prefix ((tree, bytes), binding)

pub namespace-exec-member is fn (name : ExecName) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  name
    ExecMember member then Some member
    otherwise absent

pub namespace-exec-error is fn (name : ExecName, codes : Record (inaccessible : Int, too-long : Int, missing : Int)) -> Optional Int
  absent : Optional Int is None
  name
    UnreadableExecName then Some (codes inaccessible)
    LongExecName then Some (codes too-long)
    UnsupportedExecName then Some (codes missing)
    otherwise absent

# TK-X64-READLINK-001. The adapter supplies a signed capacity, a
# checked base and a path bound. Empty-name descriptor reads need
# another owner. Keep them out of the nonempty pathname operation.
LinkPreparation is Union
  NoLinkPath : LinkRead
  LinkPath : (List Int, Int)

link-after-copy is fn (path : CopiedPath, capacity : Int) -> LinkPreparation
  path
    PathBytes bytes then LinkPath (bytes, capacity)
    IncompletePath then NoLinkPath IncompleteLinkName
    PathTooLong then NoLinkPath OverlongLinkName
    otherwise NoLinkPath UnverifiedLink

copy-link-name is fn ((prefix : List Int, limit : Int), capacity : Int) -> LinkPreparation
  capacity <= 0
    true then NoLinkPath InvalidLinkCapacity
    false then link-after-copy (namespace-copy (prefix, limit), capacity)

prepare-link is fn (source : (List Int, Int), capacity : Optional Int) -> LinkPreparation
  capacity
    None then NoLinkPath UnverifiedLink
    Some size then copy-link-name (source, size)

read-link-path is fn ((view : LinkView, base : Optional Int, remaining : Int), (bytes : List Int, capacity : Int)) -> LinkRead
  resolve-link-read (start-linked ((view, (base, bytes)), (false, remaining)), (view, capacity))

pub namespace-link-request is fn ((view : LinkView, base : Optional Int, prefix : List Int), (limit : Int, capacity : Optional Int, remaining : Int)) -> LinkRead
  prepare-link ((prefix, limit), capacity)
    NoLinkPath refusal then refusal
    LinkPath ready then read-link-path ((view, base, remaining), ready)

# TK-VFS-LINK-REPLY-001. The mount sees the pending operation. The
# namespace retained at lookup remains the only source of file names.
pending-link is fn ((tree : Namespace, request : (Int, List Int, Int, Int))) -> Optional (Int, List Int, Int, Int)
  Some request

pub namespace-link-delegation is fn (read : LinkRead) -> Optional (Int, List Int, Int, Int)
  absent : Optional (Int, List Int, Int, Int) is None
  read
    DelegatedLinkRead data then pending-link data
    otherwise absent

file-link-length is fn (path : Optional List Int, limit : Int) -> Optional List Int
  absent : Optional List Int is None
  path
    None then absent
    Some bytes then bounded-file-link (bytes, limit)

bounded-file-link is fn (bytes : List Int, limit : Int) -> Optional List Int
  absent : Optional List Int is None
  (entry-count bytes) < limit
    true then Some bytes
    false then absent

file-link-row is fn ((data : (Int, Int, List (Int, Int, List Int, Boolean, Boolean, Int, Int)), expected : Int, limit : Int), (id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int)) -> Optional List Int
  absent : Optional List Int is None
  (not (directory or external)) and ((size > 0) and (size = expected))
    false then absent
    true then file-link-length (parent-path (data, (parent, name prepend 47)), limit)

file-link-name is fn ((root-id : Int, width : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)), (id : Int, expected : Int, limit : Int)) -> Optional List Int
  absent : Optional List Int is None
  object-row (rows, id)
    None then absent
    Some row then file-link-row (((root-id, width, rows), expected, limit), row)

file-link is fn (tree : Namespace, file : (Int, Int, Int)) -> Optional List Int
  absent : Optional List Int is None
  tree
    InvalidTree then absent
    Tree data then file-link-name (data, file)

reply-text is fn (tree : Namespace, (text : Optional List Int, file : Optional (Int, Int, Int))) -> Optional List Int
  absent : Optional List Int is None
  file
    None then text
    Some data then file-only (tree, (text, data))

file-only is fn (tree : Namespace, (text : Optional List Int, data : (Int, Int, Int))) -> Optional List Int
  absent : Optional List Int is None
  text
    None then file-link (tree, data)
    Some bytes then absent

reply-prefix is fn (key : (Int, List Int, Int), text : Optional List Int) -> LinkRead
  text
    None then UnverifiedLink
    Some bytes then reply-bytes (key, bytes)

reply-bytes is fn ((owner : Int, suffix : List Int, capacity : Int), bytes : List Int) -> LinkRead
  (not (empty? bytes)) and (valid-name-bytes? bytes)
    true then link-prefix ((owner, suffix, bytes), capacity)
    false then UnverifiedLink

exhausted-link is fn (text : Optional List Int, file : Optional (Int, Int, Int)) -> LinkRead
  text
    Some bytes then UnverifiedLink
    None then exhausted-file file

exhausted-file is fn (file : Optional (Int, Int, Int)) -> LinkRead
  file
    Some data then UnverifiedLink
    None then LinkReadLookup (ResolvedName (LinkLimit, 0))

reply-link is fn ((owner : Int, suffix : List Int, remaining : Int, capacity : Int), (tree : Namespace, spent : Int, text : Optional List Int, file : Optional (Int, Int, Int))) -> LinkRead
  (spent >= 0) and (spent <= remaining)
    true then reply-prefix ((owner, suffix, capacity), reply-text (tree, (text, file)))
    false then excess-link ((spent, remaining), (text, file))

excess-link is fn ((spent : Int, remaining : Int), (text : Optional List Int, file : Optional (Int, Int, Int))) -> LinkRead
  spent = (remaining + 1)
    true then exhausted-link (text, file)
    false then UnverifiedLink

match-link is fn ((tree : Namespace, request : (Int, List Int, Int, Int)), (claim : (Int, List Int, Int, Int), spent : Int, text : Optional List Int, file : Optional (Int, Int, Int))) -> LinkRead
  request = claim
    true then reply-link (request, (tree, spent, text, file))
    false then UnverifiedLink

answer-link is fn (read : LinkRead, reply : ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))) -> LinkRead
  read
    DelegatedLinkRead data then match-link (data, reply)
    otherwise UnverifiedLink

pub namespace-resume-link is fn (read : LinkRead, report : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))) -> LinkRead
  report
    None then read
    Some reply then answer-link (read, reply)

pub LinkCompletion is Union
  LinkCount : Int
  LinkCopyFault
  LinkRejected : LinkRead
  UnconfirmedLink

link-delivery is fn (expected : List Int, (receipt : Optional List Int, fault : Boolean)) -> LinkCompletion
  fault
    true then link-fault receipt
    false then link-delivered (confirm-link-bytes (expected, receipt))

link-fault is fn (receipt : Optional List Int) -> LinkCompletion
  receipt
    None then LinkCopyFault
    Some bytes then UnconfirmedLink

link-delivered is fn (count : Optional Int) -> LinkCompletion
  count
    Some size then LinkCount size
    None then UnconfirmedLink

link-transfer is fn (expected : Optional List Int, observation : (Optional List Int, Boolean)) -> LinkCompletion
  expected
    None then UnconfirmedLink
    Some bytes then link-delivery (bytes, observation)

link-early is fn (request : LinkRead, (access : Optional (Int, List Int, Boolean), receipt : Optional List Int, fault : Boolean)) -> LinkCompletion
  access
    Some decision then UnconfirmedLink
    None then check-early-link (request, (receipt, fault))

check-early-link is fn (request : LinkRead, (receipt : Optional List Int, fault : Boolean)) -> LinkCompletion
  receipt
    Some bytes then UnconfirmedLink
    None then link-stopped (request, fault)

link-stopped is fn (request : LinkRead, fault : Boolean) -> LinkCompletion
  fault
    true then UnconfirmedLink
    false then LinkRejected request

pub namespace-link-complete is fn (request : LinkRead, (access : Optional (Int, List Int, Boolean), receipt : Optional List Int, fault : Boolean)) -> LinkCompletion
  request
    LinkSource source then link-transfer (namespace-link-payload (request, access), (receipt, fault))
    UnverifiedLink then UnconfirmedLink
    otherwise link-early (request, (access, receipt, fault))

link-walk-error is fn (found : NameResult, codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, invalid : Int, exhausted : Int)) -> Optional Int
  absent : Optional Int is None
  found
    MissingName then Some (codes missing)
    InvalidBase then Some (codes invalid-base)
    NotDirectory then Some (codes not-directory)
    ComponentTooLong then Some (codes too-long)
    LinkLimit then Some (codes exhausted)
    otherwise absent

link-error is fn (request : LinkRead, codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, invalid : Int, exhausted : Int)) -> Optional Int
  absent : Optional Int is None
  request
    InvalidLinkCapacity then Some (codes invalid)
    NotSymbolic then Some (codes invalid)
    IncompleteLinkName then Some (codes inaccessible)
    OverlongLinkName then Some (codes too-long)
    LinkReadLookup result then link-walk-error (namespace-link-result result, codes)
    otherwise absent

pub namespace-link-number is fn (completion : LinkCompletion, codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, invalid : Int, exhausted : Int)) -> Optional Int
  absent : Optional Int is None
  completion
    LinkCount size then Some size
    LinkCopyFault then Some (codes inaccessible)
    LinkRejected request then link-error (request, codes)
    UnconfirmedLink then absent

# Resolve only after copy and slot selection. A local target retains
# its snapshot, proposed description, metadata and original access intent.
pub OpenAccess is Union
  NoAccessRequest
  CopyFailure : CopiedPath
  NoOpening
  WalkResult : NameResult
  RequireDirectory
  RejectDirectoryWrite
  RejectReadOnly
  InconsistentOpen
  OpenFileTarget : (Int, (Int, Boolean, Int, Int, Int))
  OpenDirectoryTarget : (Int, (Int, Int, List (Int, Boolean, List Int)))

pub OpenTarget is Union
  NoIntent
  LocalTarget : (Namespace, Int, (Int, Boolean, Int, Int, Int), Boolean, Boolean)
  NoName : CopiedPath
  NoProposal
  NoLocalTarget : NameResult

resolve-open is fn ((tree : Namespace, id : Int, write : Boolean, required : Boolean), found : NameResult) -> OpenTarget
  namespace-metadata (tree, found)
    None then NoLocalTarget found
    Some row then LocalTarget (tree, id, row, write, required)

walk-proposed is fn ((tree : Namespace, base : Optional Int, bytes : List Int), (id : Int, write : Boolean, required : Boolean)) -> OpenTarget
  id > 0
    false then NoProposal
    true then resolve-open ((tree, id, write, required), namespace-lookup (tree, (base, bytes)))

walk-open is fn ((tree : Namespace, base : Optional Int, bytes : List Int), (proposed : Optional Int, write : Boolean, required : Boolean)) -> OpenTarget
  proposed
    None then NoProposal
    Some id then walk-proposed ((tree, base, bytes), (id, write, required))

pub namespace-open is fn ((tree : Namespace, base : Optional Int, path : CopiedPath), request : (Optional Int, Boolean, Boolean)) -> OpenTarget
  path
    PathBytes bytes then walk-open ((tree, base, bytes), request)
    otherwise NoName path

open-here is fn ((tree : Namespace, current : Int), (path : CopiedPath, request : (Optional Int, Boolean, Boolean))) -> OpenTarget
  namespace-open ((tree, Some current, path), request)

pub cwd-open is fn ((state : WorkingDirectory, path : CopiedPath), request : (Optional Int, Boolean, Boolean)) -> OpenTarget
  absent : Optional Int is None
  state
    NoDirectory then namespace-open ((InvalidTree, absent, path), request)
    AtDirectory data then open-here (data, (path, request))

# TK-DEC-266. Only existing local targets in this immutable view.
directory-kind? is fn ((object : Int, directory : Boolean, size : Int, mode : Int, links : Int)) -> Boolean
  directory

target-facts is fn ((tree : Namespace, id : Int, row : (Int, Boolean, Int, Int, Int), write : Boolean, required : Boolean)) -> Optional (Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean)
  Some (write, directory-kind? row, required, false, true, false, false, false)

pub namespace-open-facts is fn (target : OpenTarget) -> Optional (Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean)
  absent : Optional (Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean) is None
  target
    LocalTarget data then target-facts data
    otherwise absent

open-directory is fn ((tree : Namespace, id : Int), (object : Int, directory : Boolean, size : Int, mode : Int, links : Int)) -> OpenAccess
  namespace-children (tree, LocalObject object)
    Some rows then OpenDirectoryTarget (id, rows)
    None then InconsistentOpen

open-read is fn ((tree : Namespace, id : Int, row : (Int, Boolean, Int, Int, Int)), offered : Boolean) -> OpenAccess
  offered
    true then read-owner ((tree, id), row)
    false then InconsistentOpen

read-owner is fn ((tree : Namespace, id : Int), row : (Int, Boolean, Int, Int, Int)) -> OpenAccess
  directory-kind? row
    true then open-directory ((tree, id), row)
    false then OpenFileTarget (id, row)

# A policy offer cannot authorize a different kind or a write.
check-target is fn ((tree : Namespace, id : Int, row : (Int, Boolean, Int, Int, Int), write : Boolean, required : Boolean), offered : Boolean) -> OpenAccess
  directory is directory-kind? row
  required and (not directory)
    true then RequireDirectory
    false then check-intent ((tree, id, row), (write, directory, offered))

check-intent is fn ((tree : Namespace, id : Int, row : (Int, Boolean, Int, Int, Int)), (write : Boolean, directory : Boolean, offered : Boolean)) -> OpenAccess
  write
    true then reject-write directory
    false then open-read ((tree, id, row), offered)

reject-write is fn (directory : Boolean) -> OpenAccess
  directory
    true then RejectDirectoryWrite
    false then RejectReadOnly

pub namespace-access is fn (target : OpenTarget, offered : Boolean) -> OpenAccess
  target
    NoIntent then NoAccessRequest
    NoName failure then CopyFailure failure
    NoProposal then NoOpening
    NoLocalTarget result then WalkResult result
    LocalTarget data then check-target (data, offered)

# Supply an identity only after access and kind agree. Missing or
# mismatched backing cannot produce an owner receipt.
file-opening is fn ((id : Int, row : (Int, Boolean, Int, Int, Int))) -> Optional Int
  Some id

file-row is fn ((id : Int, row : (Int, Boolean, Int, Int, Int))) -> Optional (Int, Boolean, Int, Int, Int)
  Some row

# Select backing by the resolved object in the retained snapshot.
pub namespace-file-metadata is fn (result : OpenAccess) -> Optional (Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Boolean, Int, Int, Int) is None
  result
    OpenFileTarget data then file-row data
    otherwise absent

directory-opening is fn ((id : Int, rows : (Int, Int, List (Int, Boolean, List Int)))) -> Optional Int
  Some id

pub namespace-opening is fn (result : OpenAccess) -> Optional Int
  absent : Optional Int is None
  result
    OpenFileTarget data then file-opening data
    OpenDirectoryTarget data then directory-opening data
    otherwise absent

checked-backing is fn ((object : Int, directory : Boolean, size : Int, mode : Int, links : Int), (source : Int, bytes : List Int)) -> (Optional (Int, Boolean, Int, Int, Int), Optional List Int)
  (object = source) and (not directory)
    true then (Some (object, directory, size, mode, links), Some bytes)
    false then no-backing ()

no-backing is fn () -> (Optional (Int, Boolean, Int, Int, Int), Optional List Int)
  metadata : Optional (Int, Boolean, Int, Int, Int) is None
  contents : Optional List Int is None
  (metadata, contents)

file-backing is fn ((id : Int, row : (Int, Boolean, Int, Int, Int)), member : Optional (Int, List Int)) -> (Optional (Int, Boolean, Int, Int, Int), Optional List Int)
  member
    None then no-backing ()
    Some data then checked-backing (row, data)

pub namespace-backing is fn (result : OpenAccess, member : Optional (Int, List Int)) -> (Optional (Int, Boolean, Int, Int, Int), Optional List Int)
  result
    OpenFileTarget data then file-backing (data, member)
    otherwise no-backing ()

directory-rows is fn ((id : Int, rows : (Int, Int, List (Int, Boolean, List Int)))) -> Optional (Int, Int, List (Int, Boolean, List Int))
  Some rows

pub namespace-listing is fn (result : OpenAccess) -> Optional (Int, Int, List (Int, Boolean, List Int))
  absent : Optional (Int, Int, List (Int, Boolean, List Int)) is None
  result
    OpenDirectoryTarget data then directory-rows data
    otherwise absent

# TK-DEC-348. The adapter supplies a request only for a qualified mode.
# Preserve write intent, directory requirement and slot flag together.
pub OpenRequest is Union
  AdmittedOpen : (CopiedPath, Boolean, Boolean, Boolean)
  NoAdmittedOpen

copy-request is fn ((bytes : List Int, limit : Int), (write : Boolean, required : Boolean, close : Boolean)) -> OpenRequest
  AdmittedOpen (namespace-copy (bytes, limit), write, required, close)

pub namespace-request is fn (source : (List Int, Int), intent : Optional (Boolean, Boolean, Boolean)) -> OpenRequest
  intent
    None then NoAdmittedOpen
    Some facts then copy-request (source, facts)

request-slot is fn ((path : CopiedPath, write : Boolean, required : Boolean, close : Boolean)) -> (Boolean, Boolean)
  (namespace-copied? path, close)

pub namespace-slot-request is fn (request : OpenRequest) -> (Boolean, Boolean)
  request
    NoAdmittedOpen then (false, false)
    AdmittedOpen data then request-slot data

resolve-request is fn ((tree : Namespace, base : Optional Int, proposed : Optional Int), (path : CopiedPath, write : Boolean, required : Boolean, close : Boolean)) -> OpenTarget
  namespace-open ((tree, base, path), (proposed, write, required))

pub namespace-open-request is fn ((tree : Namespace, base : Optional Int), (request : OpenRequest, proposed : Optional Int)) -> OpenTarget
  request
    NoAdmittedOpen then NoIntent
    AdmittedOpen data then resolve-request ((tree, base, proposed), data)

# TK-VFS-OPEN-RESULT-001. Preserve the stage of a failure. A failed
# copy and a missing component can have the same encoded result.
copy-error is fn (path : CopiedPath, codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int)) -> Optional Int
  absent : Optional Int is None
  path
    IncompletePath then Some (codes inaccessible)
    PathTooLong then Some (codes too-long)
    EmptyPath then Some (codes missing)
    otherwise absent

walk-error is fn (result : NameResult, codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int)) -> Optional Int
  absent : Optional Int is None
  result
    MissingName then Some (codes missing)
    InvalidBase then Some (codes invalid-base)
    NotDirectory then Some (codes not-directory)
    ComponentTooLong then Some (codes too-long)
    otherwise absent

lookup-error is fn (result : OpenAccess, codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int)) -> Optional Int
  absent : Optional Int is None
  result
    WalkResult found then walk-error (found, codes)
    RequireDirectory then Some (codes not-directory)
    RejectDirectoryWrite then Some (codes directory-write)
    RejectReadOnly then Some (codes read-only)
    otherwise absent

pub namespace-open-outcome is fn (result : OpenAccess, codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int)) -> Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int)
  absent : Optional Int is None
  result
    CopyFailure path then (copy-error is copy-error (path, codes), no-slot is false, lookup-error is absent, selected is absent)
    NoOpening then (copy-error is absent, no-slot is true, lookup-error is absent, selected is absent)
    otherwise (copy-error is absent, no-slot is false, lookup-error is lookup-error (result, codes), selected is namespace-opening result)

# TK-VFS-OPENAT-BASE-001. Select the base without walking the name.
# The same walker handles absolute, cwd and confirmed descriptor paths.
pub OpenBase is Union
  StoppedOpen : OpenTarget
  ReadyOpen : (Namespace, Optional Int, List Int, Int, Boolean, Boolean)
  RelativeOpen : (Namespace, Int, List Int, Int, Boolean, Boolean)

relative-name? is fn (bytes : List Int) -> Boolean
  bytes
    Empty then false
    Entry (b, rest) then not (b = 47)

valid-selector? is fn (base : Record (current : Boolean, descriptor : Optional Int)) -> Boolean
  base descriptor
    None then base current
    Some fd then (not (base current)) and (fd >= 0)

route-name is fn ((tree : Namespace, fd : Int, bytes : List Int), (id : Int, write : Boolean, required : Boolean)) -> OpenBase
  absent : Optional Int is None
  (id > 0) and (relative-name? bytes)
    true then RelativeOpen (tree, fd, bytes, id, write, required)
    false then ReadyOpen (tree, absent, bytes, id, write, required)

choose-base is fn ((tree : Namespace, here : Int), (base : Optional Int, bytes : List Int, id : Int, write : Boolean, required : Boolean)) -> OpenBase
  base
    None then ReadyOpen (tree, Some here, bytes, id, write, required)
    Some fd then route-name ((tree, fd, bytes), (id, write, required))

begin-resolved is fn ((state : WorkingDirectory, base : Optional Int), (bytes : List Int, id : Int, write : Boolean, required : Boolean)) -> OpenBase
  state
    NoDirectory then StoppedOpen (NoLocalTarget UnavailableTree)
    AtDirectory data then choose-base (data, (base, bytes, id, write, required))

begin-copied is fn ((state : WorkingDirectory, proposed : Optional Int, base : Optional Int), (bytes : List Int, write : Boolean, required : Boolean)) -> OpenBase
  proposed
    None then StoppedOpen NoProposal
    Some id then begin-resolved ((state, base), (bytes, id, write, required))

begin-request is fn ((state : WorkingDirectory, proposed : Optional Int, base : Optional Int), (path : CopiedPath, write : Boolean, required : Boolean, close : Boolean)) -> OpenBase
  path
    PathBytes bytes then begin-copied ((state, proposed, base), (bytes, write, required))
    otherwise StoppedOpen (NoName path)

begin-selected is fn ((state : WorkingDirectory, request : OpenRequest), (proposed : Optional Int, base : Optional Int)) -> OpenBase
  request
    NoAdmittedOpen then StoppedOpen NoIntent
    AdmittedOpen data then begin-request ((state, proposed, base), data)

pub namespace-begin-open is fn ((state : WorkingDirectory, request : OpenRequest), (proposed : Optional Int, base : Record (current : Boolean, descriptor : Optional Int))) -> OpenBase
  valid-selector? base
    false then StoppedOpen NoIntent
    true then begin-selected ((state, request), (proposed, base descriptor))

pending-slot is fn ((tree : Namespace, fd : Int, bytes : List Int, id : Int, write : Boolean, required : Boolean)) -> Optional Int
  Some fd

pub namespace-base-slot is fn (start : OpenBase) -> Optional Int
  absent : Optional Int is None
  start
    RelativeOpen data then pending-slot data
    otherwise absent

# A missing reference differs from an unverified owner or unknown object.
checked-base is fn ((tree : Namespace, bytes : List Int, key : Int), (id : Int, write : Boolean, required : Boolean)) -> OpenBase
  namespace-object (tree, Some key)
    InvalidBase then StoppedOpen (NoLocalTarget UnavailableTree)
    otherwise ReadyOpen (tree, Some key, bytes, id, write, required)

confirmed-base is fn ((tree : Namespace, bytes : List Int, id : Int, write : Boolean, required : Boolean), object : Optional Int) -> OpenBase
  object
    None then StoppedOpen (NoLocalTarget InvalidBase)
    Some key then checked-base ((tree, bytes, key), (id, write, required))

base-observed is fn ((tree : Namespace, fd : Int, bytes : List Int, id : Int, write : Boolean, required : Boolean), response : Record (descriptor : Optional Int, object : Optional Int)) -> OpenBase
  selected-base? (fd, response descriptor)
    true then confirmed-base ((tree, bytes, id, write, required), response object)
    false then StoppedOpen (NoLocalTarget UnavailableTree)

selected-base? is fn (fd : Int, observed : Optional Int) -> Boolean
  observed
    None then false
    Some other then fd = other

resolve-base is fn (start : OpenBase, response : Record (descriptor : Optional Int, object : Optional Int)) -> OpenBase
  start
    RelativeOpen data then base-observed (data, response)
    otherwise start

walk-ready is fn ((tree : Namespace, base : Optional Int, bytes : List Int, id : Int, write : Boolean, required : Boolean)) -> OpenTarget
  walk-proposed ((tree, base, bytes), (id, write, required))

pub namespace-finish-open is fn (start : OpenBase, response : Record (descriptor : Optional Int, object : Optional Int)) -> OpenTarget
  resolve-base (start, response)
    StoppedOpen target then target
    ReadyOpen data then walk-ready data
    RelativeOpen data then NoLocalTarget UnavailableTree

# TK-VFS-OPEN-LINK-001. A three-fact request lacks the final follow
# choice. Keep this route distinct until the lookup has consumed it.
pub LinkedRequest is Union
  LinkIntent : (OpenRequest, Boolean)

linked-copy is fn (source : (List Int, Int), (write : Boolean, required : Boolean, close : Boolean, follow : Boolean)) -> LinkedRequest
  LinkIntent (copy-request (source, (write, required, close)), follow)

pub namespace-linked-request is fn (source : (List Int, Int), intent : Optional (Boolean, Boolean, Boolean, Boolean)) -> LinkedRequest
  intent
    None then LinkIntent (NoAdmittedOpen, false)
    Some facts then linked-copy (source, facts)

linked-slot is fn ((request : OpenRequest, follow : Boolean)) -> (Boolean, Boolean)
  namespace-slot-request request

pub namespace-linked-slot is fn (input : LinkedRequest) -> (Boolean, Boolean)
  input
    LinkIntent data then linked-slot data

pub LinkedBase is Union
  LinkBase : (OpenBase, Boolean)

begin-linked is fn ((state : WorkingDirectory, proposed : Optional Int, base : Record (current : Boolean, descriptor : Optional Int)), (request : OpenRequest, follow : Boolean)) -> LinkedBase
  LinkBase (namespace-begin-open ((state, request), (proposed, base)), follow)

pub namespace-begin-linked is fn ((state : WorkingDirectory, input : LinkedRequest), (proposed : Optional Int, base : Record (current : Boolean, descriptor : Optional Int))) -> LinkedBase
  input
    LinkIntent data then begin-linked ((state, proposed, base), data)

linked-base-slot is fn ((start : OpenBase, follow : Boolean)) -> Optional Int
  namespace-base-slot start

pub namespace-linked-base-slot is fn (start : LinkedBase) -> Optional Int
  start
    LinkBase data then linked-base-slot data

# Check the prevalidated view against the complete retained tree.
# Object numbers alone can agree across different snapshots.
directory-link-tree is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), link : (Int, List Int, Int, List Int))) -> Namespace
  Tree (root-id, limit, rows)

view-tree is fn (view : LinkView) -> Namespace
  view
    InvalidLinkView then InvalidTree
    WithoutLink tree then tree
    DirectoryLink data then directory-link-tree data

compare-tree-row is fn ((remaining : List (Int, Int, List Int, Boolean, Boolean, Int, Int), same : Boolean), row : (Int, Int, List Int, Boolean, Boolean, Int, Int)) -> (List (Int, Int, List Int, Boolean, Boolean, Int, Int), Boolean)
  remaining
    Empty then (remaining, false)
    Entry (first, rest) then (rest, same and (first = row))

complete-tree? is fn ((remaining : List (Int, Int, List Int, Boolean, Boolean, Int, Int), same : Boolean)) -> Boolean
  same and (empty? remaining)

same-rows? is fn ((root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)), (other : Int, bound : Int, saved : List (Int, Int, List Int, Boolean, Boolean, Int, Int))) -> Boolean
  matching is (root-id = other) and (limit = bound)
  checked is rows fold (saved, matching) { state, row } compare-tree-row (state, row)
  complete-tree? checked

same-snapshot? is fn (data : (Int, Int, List (Int, Int, List Int, Boolean, Boolean, Int, Int)), candidate : Namespace) -> Boolean
  candidate
    InvalidTree then false
    Tree other then same-rows? (data, other)

same-tree? is fn (tree : Namespace, candidate : Namespace) -> Boolean
  tree
    InvalidTree then false
    Tree data then same-snapshot? (data, candidate)

pub LinkedWalk is Union
  SkippedWalk : OpenTarget
  BoundWalk : (Namespace, LinkView, Optional Int, List Int, Int, Boolean, Boolean, Boolean)

bind-ready is fn ((tree : Namespace, base : Optional Int, bytes : List Int, id : Int, write : Boolean, required : Boolean), (view : LinkView, follow : Boolean)) -> LinkedWalk
  id > 0
    false then SkippedWalk NoProposal
    true then check-view ((tree, base, bytes, id, write, required), (view, follow))

check-view is fn ((tree : Namespace, base : Optional Int, bytes : List Int, id : Int, write : Boolean, required : Boolean), (view : LinkView, follow : Boolean)) -> LinkedWalk
  same-tree? (tree, view-tree view)
    true then BoundWalk (tree, view, base, bytes, id, write, required, follow)
    false then SkippedWalk (NoLocalTarget UnavailableTree)

prepare-linked is fn ((start : OpenBase, follow : Boolean), (response : Record (descriptor : Optional Int, object : Optional Int), view : LinkView)) -> LinkedWalk
  resolve-base (start, response)
    StoppedOpen target then SkippedWalk target
    ReadyOpen data then bind-ready (data, (view, follow))
    RelativeOpen data then SkippedWalk (NoLocalTarget UnavailableTree)

pub namespace-prepare-linked is fn (start : LinkedBase, (response : Record (descriptor : Optional Int, object : Optional Int), view : LinkView)) -> LinkedWalk
  start
    LinkBase data then prepare-linked (data, (response, view))

pub LinkedOpen is Union
  LinkOpening : (OpenTarget, Int)
  DelegatedOpen : (LinkView, (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int))

# A selected final link is never a directory. The directory check
# precedes the ordinary refusal to open that link.
selected-link-kind is fn (found : NameResult, required : Boolean) -> NameResult
  required
    true then NotDirectory
    false then found

open-link-kind is fn (found : NameResult, required : Boolean) -> NameResult
  found
    FinalLink link then selected-link-kind (found, required)
    otherwise found

# TK-VFS-OPEN-DELEGATION-001. Keep the original proposal and lookup
# decisions together. None names the owner's own directory.
forward-open is fn ((owner : Int, suffix : List Int), (view : LinkView, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)) -> LinkedOpen
  DelegatedOpen (view, (owner, Some suffix, id, write, required, follow, remaining))

finish-linked is fn ((tree : Namespace, view : LinkView, id : Int, write : Boolean, required : Boolean, follow : Boolean), (found : NameResult, remaining : Int)) -> LinkedOpen
  absent : Optional List Int is None
  found
    ExternalDirectory owner then DelegatedOpen (view, (owner, absent, id, write, required, follow, remaining))
    ExternalPath pair then forward-open (pair, (view, id, write, required, follow, remaining))
    otherwise LinkOpening (resolve-open ((tree, id, write, required), open-link-kind (found, required)), remaining)

walk-linked is fn ((tree : Namespace, view : LinkView, base : Optional Int, bytes : List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean), budget : Int) -> LinkedOpen
  start-linked ((view, (base, bytes)), (follow, budget))
    ResolvedName data then finish-linked ((tree, view, id, write, required, follow), data)

pub namespace-finish-linked is fn (plan : LinkedWalk, budget : Int) -> LinkedOpen
  plan
    SkippedWalk target then LinkOpening (target, budget)
    BoundWalk data then walk-linked (data, budget)

linked-target is fn ((target : OpenTarget, remaining : Int)) -> OpenTarget
  target

delegated-target is fn ((owner : Int, suffix : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)) -> OpenTarget
  suffix
    None then NoLocalTarget (ExternalDirectory owner)
    Some bytes then NoLocalTarget (ExternalPath (owner, bytes))

delegated-request is fn (
  (view : LinkView, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int))
) -> (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  request

pub namespace-linked-target is fn (result : LinkedOpen) -> OpenTarget
  result
    LinkOpening data then linked-target data
    DelegatedOpen data then delegated-target (delegated-request data)

remaining-links is fn ((target : OpenTarget, remaining : Int)) -> Int
  remaining

delegated-links is fn ((owner : Int, suffix : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)) -> Int
  remaining

pub namespace-linked-remaining is fn (result : LinkedOpen) -> Int
  result
    LinkOpening data then remaining-links data
    DelegatedOpen data then delegated-links (delegated-request data)

pub namespace-open-delegation is fn (result : LinkedOpen) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
  result
    LinkOpening data then absent
    DelegatedOpen data then Some (delegated-request data)

# TK-DEC-511. A provider returns the previous request, its replacement
# text and the untouched remainder. Only this view can choose the root.
unavailable-step is fn () -> LinkedOpen
  LinkOpening (NoLocalTarget UnavailableTree, 0)

after-link? is fn ((bytes : List Int, tail : List Int), cut : Int) -> Boolean
  empty : List Int is Empty
  previous is bytes select-index ((cut - 1) .. cut)
  suffix is bytes select-index (cut .. (entry-count bytes))
  (not (previous = (empty append 47))) and (suffix = tail)

link-tail? is fn (bytes : List Int, tail : List Int) -> Boolean
  cut is (entry-count bytes) - (entry-count tail)
  (cut > 0) and (not (relative-name? tail))
    false then false
    true then after-link? ((bytes, tail), cut)

valid-link-reply? is fn (
  follow : Boolean, (original : List Int, replacement : List Int, tail : List Int)
) -> Boolean
  text is (not (empty? replacement)) and (valid-name-bytes? replacement)
  step is (follow or (not (empty? tail))) and (link-tail? (original, tail))
  text and step

resume-path is fn (
  (view : LinkView, owner : Int, id : Int, required : Boolean, follow : Boolean, left : Int),
  bytes : List Int
) -> LinkedOpen
  base : Optional Int is None
  relative-name? bytes
    true then DelegatedOpen (view, (owner, Some bytes, id, false, required, follow, left))
    false then walk-linked ((view-tree view, view, base, bytes, id, false, required, follow), left)

resume-link is fn (
  (view : LinkView, owner : Int, id : Int, required : Boolean, follow : Boolean, remaining : Int),
  (original : List Int, replacement : List Int, tail : List Int)
) -> LinkedOpen
  valid-link-reply? (follow, (original, replacement, tail))
    false then unavailable-step ()
    true then resume-path ((view, owner, id, required, follow, remaining - 1), replacement concat tail)

resume-request is fn (
  (view : LinkView, replacement : List Int, tail : List Int),
  (owner : Int, path : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)
) -> LinkedOpen
  path
    None then unavailable-step ()
    Some original then resume-link ((view, owner, id, required, follow, remaining), (original, replacement, tail))

restartable? is fn (
  (owner : Int, path : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)
) -> Boolean
  ((owner > 0) and (id > 0)) and ((not write) and (remaining > 0))

checked-restart is fn (
  (view : LinkView, pending : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (returned : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), replacement : List Int, tail : List Int)
) -> LinkedOpen
  (restartable? pending) and (pending = returned)
    false then unavailable-step ()
    true then resume-request ((view, replacement, tail), pending)

resume-delegation is fn (
  (view : LinkView, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  reply : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), List Int, List Int)
) -> LinkedOpen
  reply
    None then unavailable-step ()
    Some data then checked-restart ((view, request), data)

pub namespace-resume-open is fn (
  pending : LinkedOpen,
  reply : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), List Int, List Int)
) -> LinkedOpen
  pending
    LinkOpening data then unavailable-step ()
    DelegatedOpen data then resume-delegation (data, reply)

link-error? is fn (result : NameResult) -> Boolean
  result
    FinalLink link then true
    LinkLimit then true
    otherwise false

open-loop? is fn (result : OpenAccess) -> Boolean
  result
    WalkResult found then link-error? found
    otherwise false

pub namespace-linked-outcome is fn (result : OpenAccess, (codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int), loop-code : Int)) -> Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int)
  outcome is namespace-open-outcome (result, codes)
  open-loop? result
    true then outcome with (lookup-error is Some loop-code)
    false then outcome

# TK-VFS-STAT-AT-001. Copying produces an observation, never a slot
# proposal. Retain the namespace while waiting for the original owner.
pub StatObservation is Union
  StatValues : (Int, Boolean, Int, Int, Int)
  StatLookup : NameResult
  StatCopyFailure : CopiedPath
  StatRejectedFlags
  StatUnavailable

pub StatRequest is Union
  StatStopped : StatObservation
  StatPath : (Namespace, Optional Int, List Int)
  StatSlot : (Namespace, Int, List Int)

stat-copy is fn ((prefix : Optional List Int, limit : Int), allow-empty : Boolean) -> CopiedPath
  prefix
    Some bytes then namespace-copy (bytes, limit)
    None then null-name allow-empty

null-name is fn (allow-empty : Boolean) -> CopiedPath
  allow-empty
    true then EmptyPath
    false then IncompletePath

stat-by-number is fn ((tree : Namespace, fd : Int), bytes : List Int) -> StatRequest
  bytes
    Empty then StatSlot (tree, fd, bytes)
    Entry (b, rest) then stat-named ((tree, fd, bytes), b)

stat-named is fn ((tree : Namespace, fd : Int, bytes : List Int), first-byte : Int) -> StatRequest
  absent : Optional Int is None
  first-byte = 47
    true then StatPath (tree, absent, bytes)
    false then StatSlot (tree, fd, bytes)

stat-from is fn ((tree : Namespace, here : Int), (base : Optional Int, bytes : List Int)) -> StatRequest
  base
    None then StatPath (tree, Some here, bytes)
    Some fd then stat-by-number ((tree, fd), bytes)

stat-route is fn (state : WorkingDirectory, input : (Optional Int, List Int)) -> StatRequest
  state
    NoDirectory then StatStopped StatUnavailable
    AtDirectory data then stat-from (data, input)

stat-admitted is fn ((state : WorkingDirectory, base : Optional Int), path : CopiedPath) -> StatRequest
  path
    PathBytes bytes then stat-route (state, (base, bytes))
    otherwise StatStopped (StatCopyFailure path)

stat-check is fn ((state : WorkingDirectory, base : Optional Int, path : CopiedPath), accepted : Boolean) -> StatRequest
  accepted
    true then stat-admitted ((state, base), path)
    false then StatStopped StatRejectedFlags

# Only an admitted empty selection can take the direct descriptor route.
stat-copied is fn ((state : WorkingDirectory, path : CopiedPath), (base : Optional Int, allow-empty : Boolean, named : Boolean, direct : Boolean)) -> StatRequest
  path
    InvalidPathInput then StatStopped StatUnavailable
    EmptyPath then stat-empty-choice ((state, base), (allow-empty, named, direct))
    otherwise stat-check ((state, base, path), named)

stat-empty-choice is fn ((state : WorkingDirectory, base : Optional Int), (allow-empty : Boolean, named : Boolean, direct : Boolean)) -> StatRequest
  empty : List Int is Empty
  allow-empty and direct
    true then stat-route (state, (base, empty))
    false then stat-check ((state, base, EmptyPath), named and (not allow-empty))

stat-input is fn ((state : WorkingDirectory, prefix : Optional List Int, limit : Int), (base : Optional Int, allow-empty : Boolean, named : Boolean, direct : Boolean)) -> StatRequest
  limit > 0
    true then stat-copied ((state, stat-copy ((prefix, limit), allow-empty)), (base, allow-empty, named, direct))
    false then StatStopped StatUnavailable

pub namespace-begin-stat is fn ((state : WorkingDirectory, prefix : Optional List Int, limit : Int), options : Optional (Optional Int, Boolean, Boolean, Boolean)) -> StatRequest
  options
    None then StatStopped StatUnavailable
    Some args then stat-input ((state, prefix, limit), args)

# TK-VFS-INHERITED-OBSERVATION-001. A relative name needs a base,
# even when the same slot could be observed directly with an empty name.
stat-selection is fn ((tree : Namespace, fd : Int, bytes : List Int)) -> Record (descriptor : Optional Int, direct : Boolean)
  (descriptor is Some fd, direct is empty? bytes)

pub namespace-stat-selection is fn (request : StatRequest) -> Record (descriptor : Optional Int, direct : Boolean)
  absent : Optional Int is None
  request
    StatSlot data then stat-selection data
    otherwise (descriptor is absent, direct is false)

pub namespace-stat-slot is fn (request : StatRequest) -> Optional Int
  selected is namespace-stat-selection request
  selected descriptor

stat-found is fn (tree : Namespace, found : NameResult) -> StatObservation
  namespace-metadata (tree, found)
    None then StatLookup found
    Some row then StatValues row

stat-walk is fn ((tree : Namespace, base : Optional Int, bytes : List Int)) -> StatObservation
  bytes
    Empty then stat-found (tree, namespace-object (tree, base))
    otherwise stat-found (tree, namespace-lookup (tree, (base, bytes)))

# The directory owner already compared the complete listing. A file
# owner supplies its retained facts, including the exact backing size.
stat-agrees? is fn ((id : Int, directory : Boolean, size : Int, mode : Int, links : Int), file : Optional (Int, Boolean, Int, Int, Int)) -> Boolean
  file
    None then directory
    Some row then (not directory) and (row = (id, directory, size, mode, links))

stat-verified is fn (row : (Int, Boolean, Int, Int, Int), file : Optional (Int, Boolean, Int, Int, Int)) -> StatObservation
  stat-agrees? (row, file)
    true then StatValues row
    false then StatUnavailable

stat-on-object is fn ((tree : Namespace, key : Int), file : Optional (Int, Boolean, Int, Int, Int)) -> StatObservation
  namespace-metadata (tree, namespace-object (tree, Some key))
    None then StatUnavailable
    Some row then stat-verified (row, file)

stat-confirmed is fn ((tree : Namespace, key : Int, bytes : List Int), file : Optional (Int, Boolean, Int, Int, Int)) -> StatRequest
  observation is stat-on-object ((tree, key), file)
  bytes
    Empty then StatStopped observation
    otherwise stat-relative ((tree, key, bytes), observation)

stat-relative is fn ((tree : Namespace, key : Int, bytes : List Int), observation : StatObservation) -> StatRequest
  observation
    StatValues fields then StatPath (tree, Some key, bytes)
    otherwise StatStopped observation

stat-response is fn ((tree : Namespace, bytes : List Int), (object : Optional Int, file : Optional (Int, Boolean, Int, Int, Int))) -> StatRequest
  object
    None then stat-missing file
    Some key then stat-confirmed ((tree, key, bytes), file)

stat-missing is fn (file : Optional (Int, Boolean, Int, Int, Int)) -> StatRequest
  file
    None then StatStopped (StatLookup InvalidBase)
    Some row then StatStopped StatUnavailable

stat-with-slot is fn ((tree : Namespace, fd : Int, bytes : List Int), (response : Record (descriptor : Optional Int, object : Optional Int), file : Optional (Int, Boolean, Int, Int, Int))) -> StatRequest
  selected-base? (fd, response descriptor)
    true then stat-response ((tree, bytes), (response object, file))
    false then StatStopped StatUnavailable

stat-resolved is fn (request : StatRequest, (response : Record (descriptor : Optional Int, object : Optional Int), file : Optional (Int, Boolean, Int, Int, Int))) -> StatRequest
  request
    StatSlot data then stat-with-slot (data, (response, file))
    otherwise request

pub namespace-finish-stat is fn (request : StatRequest, (response : Record (descriptor : Optional Int, object : Optional Int), file : Optional (Int, Boolean, Int, Int, Int))) -> StatObservation
  stat-resolved (request, (response, file))
    StatStopped outcome then outcome
    StatPath data then stat-walk data
    StatSlot data then StatUnavailable

pub namespace-stat-values is fn (result : StatObservation) -> Optional (Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Boolean, Int, Int, Int) is None
  result
    StatValues fields then Some fields
    otherwise absent

# TK-VFS-STAT-RESULT-001. fstat always asks for a slot. A missing
# normalized input cannot select the working directory.
pub namespace-begin-fstat is fn (state : WorkingDirectory, selected : Optional Int) -> StatRequest
  selected
    None then StatStopped StatUnavailable
    Some fd then stat-descriptor (state, fd)

stat-descriptor is fn (state : WorkingDirectory, fd : Int) -> StatRequest
  empty : List Int is Empty
  fd < 0
    true then StatStopped StatUnavailable
    false then stat-route (state, (Some fd, empty))

# Pair this decision with namespace-stat-values of the same observation.
pub namespace-stat-error is fn (result : StatObservation, (codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int), invalid-flags : Int)) -> Optional Int
  absent : Optional Int is None
  result
    StatRejectedFlags then Some invalid-flags
    StatCopyFailure path then copy-error (path, codes)
    StatLookup found then walk-error (found, codes)
    otherwise absent

# TK-VFS-STAT-LINK-001. Keep the last-component choice attached to
# the saved request while consulting the original descriptor owner.
pub LinkedStatRequest is Union
  StatChoice : (StatRequest, Boolean)

# TK-LINUX-PROC-ROOT-STAT-001. A direct slot request has no final
# component. Resolve its owner just as for a confirmed empty name.
pub namespace-begin-linked-fstat is fn (state : WorkingDirectory, selected : Optional Int) -> LinkedStatRequest
  StatChoice (namespace-begin-fstat (state, selected), false)

linked-stat-input is fn ((state : WorkingDirectory, prefix : Optional List Int, limit : Int), (base : Optional Int, allow-empty : Boolean, named : Boolean, direct : Boolean, follow : Boolean)) -> LinkedStatRequest
  StatChoice (stat-input ((state, prefix, limit), (base, allow-empty, named, direct)), follow)

pub namespace-begin-linked-stat is fn ((state : WorkingDirectory, prefix : Optional List Int, limit : Int), options : Optional (Optional Int, Boolean, Boolean, Boolean, Boolean)) -> LinkedStatRequest
  options
    None then StatChoice (StatStopped StatUnavailable, false)
    Some args then linked-stat-input ((state, prefix, limit), args)

linked-stat-selection is fn ((request : StatRequest, follow : Boolean)) -> Record (descriptor : Optional Int, direct : Boolean)
  namespace-stat-selection request

pub namespace-linked-stat-selection is fn (start : LinkedStatRequest) -> Record (descriptor : Optional Int, direct : Boolean)
  start
    StatChoice data then linked-stat-selection data

# An external directory may be a base. Its own metadata stays with
# that owner. Local files and directories use the original checks.
external-stat is fn ((tree : Namespace, key : Int, bytes : List Int), file : Optional (Int, Boolean, Int, Int, Int)) -> StatRequest
  file
    Some row then StatStopped StatUnavailable
    None then StatPath (tree, Some key, bytes)

stat-from-slot is fn ((tree : Namespace, bytes : List Int), (object : Optional Int, file : Optional (Int, Boolean, Int, Int, Int))) -> StatRequest
  namespace-object (tree, object)
    ExternalDirectory key then external-stat ((tree, key, bytes), file)
    otherwise stat-response ((tree, bytes), (object, file))

linked-stat-slot is fn ((tree : Namespace, fd : Int, bytes : List Int), (response : Record (descriptor : Optional Int, object : Optional Int), file : Optional (Int, Boolean, Int, Int, Int))) -> StatRequest
  selected-base? (fd, response descriptor)
    true then stat-from-slot ((tree, bytes), (response object, file))
    false then StatStopped StatUnavailable

resolve-linked-stat is fn (request : StatRequest, (response : Record (descriptor : Optional Int, object : Optional Int), file : Optional (Int, Boolean, Int, Int, Int))) -> StatRequest
  request
    StatSlot data then linked-stat-slot (data, (response, file))
    otherwise request

pub LinkedStatPlan is Union
  StatWithoutWalk : StatObservation
  StatWithWalk : (Namespace, LinkView, Optional Int, List Int, Boolean)

plan-stat-path is fn ((tree : Namespace, base : Optional Int, bytes : List Int), (view : LinkView, follow : Boolean)) -> LinkedStatPlan
  bytes
    Empty then StatWithoutWalk (stat-found (tree, namespace-object (tree, base)))
    otherwise check-stat-view ((tree, base, bytes), (view, follow))

check-stat-view is fn ((tree : Namespace, base : Optional Int, bytes : List Int), (view : LinkView, follow : Boolean)) -> LinkedStatPlan
  same-tree? (tree, view-tree view)
    true then StatWithWalk (tree, view, base, bytes, follow)
    false then StatWithoutWalk StatUnavailable

plan-linked-stat is fn ((request : StatRequest, follow : Boolean), (response : Record (descriptor : Optional Int, object : Optional Int), file : Optional (Int, Boolean, Int, Int, Int), view : LinkView)) -> LinkedStatPlan
  resolve-linked-stat (request, (response, file))
    StatStopped outcome then StatWithoutWalk outcome
    StatPath data then plan-stat-path (data, (view, follow))
    StatSlot data then StatWithoutWalk StatUnavailable

pub namespace-prepare-linked-stat is fn (start : LinkedStatRequest, (response : Record (descriptor : Optional Int, object : Optional Int), file : Optional (Int, Boolean, Int, Int, Int), view : LinkView)) -> LinkedStatPlan
  start
    StatChoice data then plan-linked-stat (data, (response, file, view))

pub LinkedStat is Union
  ObservedStat : (StatObservation, Int)
  DelegatedStat : (LinkView, (Int, List Int, Boolean, Int))

forward-stat is fn ((owner : Int, suffix : List Int), (view : LinkView, follow : Boolean, remaining : Int)) -> LinkedStat
  DelegatedStat (view, (owner, suffix, follow, remaining))

observed-stat is fn ((tree : Namespace, view : LinkView, follow : Boolean), (found : NameResult, remaining : Int)) -> LinkedStat
  found
    ExternalPath pair then forward-stat (pair, (view, follow, remaining))
    otherwise ObservedStat (stat-found (tree, found), remaining)

walk-linked-stat is fn ((tree : Namespace, view : LinkView, base : Optional Int, bytes : List Int, follow : Boolean), budget : Int) -> LinkedStat
  start-linked ((view, (base, bytes)), (follow, budget))
    ResolvedName data then observed-stat ((tree, view, follow), data)

pub namespace-finish-linked-stat is fn (plan : LinkedStatPlan, budget : Int) -> LinkedStat
  plan
    StatWithoutWalk outcome then ObservedStat (outcome, budget)
    StatWithWalk data then walk-linked-stat (data, budget)

stat-result is fn ((outcome : StatObservation, remaining : Int)) -> StatObservation
  outcome

delegated-stat-request is fn ((view : LinkView, request : (Int, List Int, Boolean, Int))) -> (Int, List Int, Boolean, Int)
  request

delegated-name-stat is fn ((owner : Int, suffix : List Int, follow : Boolean, remaining : Int)) -> StatObservation
  StatLookup (ExternalPath (owner, suffix))

pub namespace-stat-observation is fn (result : LinkedStat) -> StatObservation
  result
    ObservedStat data then stat-result data
    DelegatedStat data then delegated-name-stat (delegated-stat-request data)

pub namespace-stat-delegation is fn (result : LinkedStat) -> Optional (Int, List Int, Boolean, Int)
  absent : Optional (Int, List Int, Boolean, Int) is None
  result
    ObservedStat data then absent
    DelegatedStat data then Some (delegated-stat-request data)

# TK-DEC-566. Only the retained view can resolve an absolute target.
# A relative reply already includes the provider's parent prefix.
resume-stat-path is fn (
  (view : LinkView, owner : Int, follow : Boolean, left : Int), bytes : List Int
) -> LinkedStat
  base : Optional Int is None
  relative-name? bytes
    true then DelegatedStat (view, (owner, bytes, follow, left))
    false then walk-linked-stat ((view-tree view, view, base, bytes, follow), left)

resume-stat-link is fn (
  (view : LinkView, replacement : List Int, tail : List Int),
  (owner : Int, original : List Int, follow : Boolean, remaining : Int)
) -> LinkedStat
  live is (owner > 0) and (remaining > 0)
  live and (valid-link-reply? (follow, (original, replacement, tail)))
    false then ObservedStat (StatUnavailable, 0)
    true then resume-stat-path ((view, owner, follow, remaining - 1), replacement concat tail)

checked-stat-restart is fn (
  (view : LinkView, pending : (Int, List Int, Boolean, Int)),
  (returned : (Int, List Int, Boolean, Int), replacement : List Int, tail : List Int)
) -> LinkedStat
  pending = returned
    false then ObservedStat (StatUnavailable, 0)
    true then resume-stat-link ((view, replacement, tail), pending)

resume-stat-delegation is fn (
  (view : LinkView, pending : (Int, List Int, Boolean, Int)),
  reply : Optional ((Int, List Int, Boolean, Int), List Int, List Int)
) -> LinkedStat
  reply
    None then ObservedStat (StatUnavailable, 0)
    Some fields then checked-stat-restart ((view, pending), fields)

pub namespace-resume-stat is fn (
  pending : LinkedStat,
  reply : Optional ((Int, List Int, Boolean, Int), List Int, List Int)
) -> LinkedStat
  pending
    ObservedStat data then ObservedStat (StatUnavailable, 0)
    DelegatedStat data then resume-stat-delegation (data, reply)

stat-link is fn (found : NameResult) -> Optional (Int, List Int, List Int)
  absent : Optional (Int, List Int, List Int) is None
  found
    FinalLink link then Some link
    otherwise absent

pub namespace-stat-link is fn (observation : StatObservation) -> Optional (Int, List Int, List Int)
  absent : Optional (Int, List Int, List Int) is None
  observation
    StatLookup found then stat-link found
    otherwise absent

stat-mount is fn (found : NameResult) -> Optional Int
  absent : Optional Int is None
  found
    ExternalDirectory owner then Some owner
    otherwise absent

pub namespace-stat-mount is fn (observation : StatObservation) -> Optional Int
  absent : Optional Int is None
  observation
    StatLookup found then stat-mount found
    otherwise absent

stat-link-failure is fn (found : NameResult, exhausted : Int) -> Optional Int
  absent : Optional Int is None
  found
    LinkLimit then Some exhausted
    otherwise absent

pub namespace-linked-stat-error is fn (result : StatObservation, (codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int), invalid-flags : Int, exhausted : Int)) -> Optional Int
  ordinary is namespace-stat-error (result, (codes, invalid-flags))
  ordinary
    Some code then ordinary
    None then extra-stat-error (result, exhausted)

extra-stat-error is fn (result : StatObservation, exhausted : Int) -> Optional Int
  absent : Optional Int is None
  result
    StatLookup found then stat-link-failure (found, exhausted)
    otherwise absent

# TK-VFS-CWD-CALL-001. Keep the original cwd until permission on
# the selected directory is confirmed. No descriptor is retained.
pub CwdPlan is Union
  CwdStopped : (WorkingDirectory, Optional Int)
  CwdTarget : (WorkingDirectory, Int)

cwd-unavailable is fn (original : WorkingDirectory) -> CwdPlan
  absent : Optional Int is None
  CwdStopped (original, absent)

cwd-walked is fn ((original : WorkingDirectory, found : NameResult), codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int)) -> CwdPlan
  found
    LocalObject id then CwdTarget (original, id)
    ExternalDirectory id then CwdTarget (original, id)
    otherwise CwdStopped (original, walk-error (found, codes))

pub cwd-by-path is fn (original : WorkingDirectory, (path : CopiedPath, codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int))) -> CwdPlan
  path
    PathBytes bytes then cwd-walked ((original, cwd-result (cwd-change (original, bytes))), codes)
    otherwise CwdStopped (original, copy-error (path, codes))

# TK-VFS-CWD-LINK-001. A link can change the lookup base, never the
# retained directory. Only cwd-finish may commit the selected target.
pub LinkedCwd is Union
  CwdCopyFailure : (WorkingDirectory, CopiedPath)
  CwdLookup : (WorkingDirectory, LinkResolution)

cwd-walk-linked is fn ((tree : Namespace, current : Int), (bytes : List Int, view : LinkView, budget : Int)) -> LinkResolution
  same-tree? (tree, view-tree view)
    true then start-linked ((view, (Some current, bytes)), (true, budget))
    false then ResolvedName (UnavailableTree, budget)

cwd-linked-name is fn (original : WorkingDirectory, (bytes : List Int, view : LinkView, budget : Int)) -> LinkResolution
  original
    NoDirectory then ResolvedName (UnavailableTree, budget)
    AtDirectory data then cwd-walk-linked (data, (bytes, view, budget))

pub cwd-lookup-linked is fn ((original : WorkingDirectory, path : CopiedPath), (view : LinkView, budget : Int)) -> LinkedCwd
  path
    PathBytes bytes then CwdLookup (original, cwd-linked-name (original, (bytes, view, budget)))
    otherwise CwdCopyFailure (original, path)

cwd-link-selected is fn (original : WorkingDirectory, found : NameResult) -> NameResult
  original
    NoDirectory then UnavailableTree
    AtDirectory data then cwd-result (choose-name (data, found))

cwd-link-result is fn ((original : WorkingDirectory, result : LinkResolution), (codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int), exhausted : Int)) -> CwdPlan
  found is namespace-link-result result
  found
    LinkLimit then CwdStopped (original, Some exhausted)
    otherwise cwd-walked ((original, cwd-link-selected (original, found)), codes)

cwd-copy-failed is fn ((original : WorkingDirectory, path : CopiedPath), codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int)) -> CwdPlan
  CwdStopped (original, copy-error (path, codes))

pub cwd-linked-plan is fn (lookup : LinkedCwd, (codes : Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, directory-write : Int, read-only : Int), exhausted : Int)) -> CwdPlan
  lookup
    CwdCopyFailure data then cwd-copy-failed (data, codes)
    CwdLookup data then cwd-link-result (data, (codes, exhausted))

cwd-forward is fn ((owner : Int, suffix : List Int), remaining : Int) -> Optional (Int, List Int, Int)
  Some (owner, suffix, remaining)

cwd-delegated-name is fn ((found : NameResult, remaining : Int)) -> Optional (Int, List Int, Int)
  absent : Optional (Int, List Int, Int) is None
  found
    ExternalPath pair then cwd-forward (pair, remaining)
    otherwise absent

cwd-delegated is fn ((original : WorkingDirectory, result : LinkResolution)) -> Optional (Int, List Int, Int)
  result
    ResolvedName data then cwd-delegated-name data

pub cwd-link-delegation is fn (lookup : LinkedCwd) -> Optional (Int, List Int, Int)
  absent : Optional (Int, List Int, Int) is None
  lookup
    CwdCopyFailure data then absent
    CwdLookup data then cwd-delegated data

# The descriptor adapter has already established the target type.
# A different type or missing identity here contradicts its report.
cwd-directory is fn (original : WorkingDirectory, found : NameResult) -> CwdPlan
  found
    LocalObject id then CwdTarget (original, id)
    otherwise cwd-unavailable original

cwd-confirmed is fn (original : WorkingDirectory, reply : Record (object : Optional Int, error : Optional Int)) -> CwdPlan
  reply error
    None then cwd-directory (original, cwd-result (cwd-resolved (original, reply object)))
    Some number then cwd-unavailable original

pub cwd-by-descriptor is fn (original : WorkingDirectory, reply : Record (object : Optional Int, error : Optional Int)) -> CwdPlan
  reply object
    None then CwdStopped (original, reply error)
    Some id then cwd-confirmed (original, reply)

# TK-VFS-CWD-MOUNT-001. A filesystem's dot inode does not identify
# its mount. Resolve the owner's absolute path in the retained tree.
cwd-mount-target is fn ((original : WorkingDirectory, id : Int), found : NameResult) -> CwdPlan
  found
    ExternalDirectory owner then cwd-match-mount ((original, id), owner)
    otherwise cwd-unavailable original

cwd-match-mount is fn ((original : WorkingDirectory, id : Int), owner : Int) -> CwdPlan
  id = owner
    true then CwdTarget (original, id)
    false then cwd-unavailable original

cwd-mount-name is fn ((tree : Namespace, current : Int), (id : Int, path : List Int)) -> CwdPlan
  absent : Optional Int is None
  cwd-mount-target ((AtDirectory (tree, current), id), namespace-lookup (tree, (absent, path)))

cwd-confirm-mount is fn (original : WorkingDirectory, (id : Int, error : Optional Int, path : List Int)) -> CwdPlan
  error
    Some code then cwd-unavailable original
    None then cwd-find-mount (original, (id, path))

cwd-find-mount is fn (original : WorkingDirectory, request : (Int, List Int)) -> CwdPlan
  original
    NoDirectory then cwd-unavailable original
    AtDirectory data then cwd-mount-name (data, request)

pub cwd-by-mounted-descriptor is fn (original : WorkingDirectory, (reply : Record (object : Optional Int, error : Optional Int), path : List Int)) -> CwdPlan
  reply object
    None then CwdStopped (original, reply error)
    Some id then cwd-confirm-mount (original, (id, reply error, path))

cwd-target-id is fn ((original : WorkingDirectory, id : Int)) -> Optional Int
  Some id

pub cwd-permission-target is fn (plan : CwdPlan) -> Optional Int
  absent : Optional Int is None
  plan
    CwdTarget data then cwd-target-id data
    CwdStopped data then absent

pub CwdCompletion is Union
  CwdReturned : (WorkingDirectory, Optional Int)

cwd-unchanged is fn (original : WorkingDirectory) -> CwdCompletion
  absent : Optional Int is None
  CwdReturned (original, absent)

cwd-error is fn (original : WorkingDirectory, code : Int) -> CwdCompletion
  code < 0
    true then CwdReturned (original, Some code)
    false then cwd-unchanged original

cwd-failure is fn (original : WorkingDirectory, error : Optional Int) -> CwdCompletion
  error
    None then cwd-unchanged original
    Some code then cwd-error (original, code)

cwd-stopped is fn ((original : WorkingDirectory, error : Optional Int), access : Optional (Int, Boolean)) -> CwdCompletion
  access
    None then cwd-failure (original, error)
    Some decision then cwd-unchanged original

cwd-authorized is fn ((original : WorkingDirectory, id : Int), (allowed : Boolean, denied : Int)) -> CwdCompletion
  allowed
    true then CwdReturned (cwd-state (cwd-resolved (original, Some id)), Some 0)
    false then cwd-error (original, denied)

cwd-permission is fn ((original : WorkingDirectory, id : Int, denied : Int), (observed : Int, allowed : Boolean)) -> CwdCompletion
  observed = id
    true then cwd-authorized ((original, id), (allowed, denied))
    false then cwd-unchanged original

cwd-checked is fn ((original : WorkingDirectory, id : Int), (access : Optional (Int, Boolean), denied : Int)) -> CwdCompletion
  access
    None then cwd-unchanged original
    Some decision then cwd-permission ((original, id, denied), decision)

pub cwd-finish is fn (plan : CwdPlan, (access : Optional (Int, Boolean), denied : Int)) -> CwdCompletion
  plan
    CwdStopped data then cwd-stopped (data, access)
    CwdTarget data then cwd-checked (data, (access, denied))

cwd-final is fn ((state : WorkingDirectory, number : Optional Int)) -> WorkingDirectory
  state

cwd-return is fn ((state : WorkingDirectory, number : Optional Int)) -> Optional Int
  number

pub cwd-after is fn (completion : CwdCompletion) -> WorkingDirectory
  completion
    CwdReturned data then cwd-final data

pub cwd-number is fn (completion : CwdCompletion) -> Optional Int
  completion
    CwdReturned data then cwd-return data

# TK-VFS-LOCAL-SEARCH-001. Freeze the caller's tree, working directory,
# extra symbolic names and directory search decisions for this lookup.
pub SearchView is Union
  UnknownView
  SearchHere : (Namespace, Int, List (Int, List Int, List Int), List Int, List Int)

pub FileSearch is Union
  UnknownSearch
  DirectoryDenied
  NameAbsent
  LongComponent
  DirectoryRequired
  TooManyLinks
  FoundDirectory
  OtherOwner : (Int, List Int, Int)
  FoundFile : (Int, Int, Int)

local-parent? is fn ((id : Int, parent : Int, name : List Int, directory : Boolean, external : Boolean, size : Int, mode : Int)) -> Boolean
  directory and (not external)

valid-parent? is fn (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), parent : Int) -> Boolean
  object-row (rows, parent)
    None then false
    Some row then local-parent? row

valid-symbol? is fn (
  (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, links : List (Int, List Int, List Int)),
  (parent : Int, key : List Int, target : List Int)
) -> Boolean
  unique is (entry-count (links select { (p, k, t) } (parent = p) and (key = k))) = 1
  collision is rows fold false { used, (i, p, k, d, x, s, m) } used or ((p = parent) and (key = k))
  named is (component-ok? (key, limit)) and ((not (empty? target)) and (valid-name-bytes? target))
  (unique and (not collision)) and (named and (valid-parent? (rows, parent)))

search-index is fn (
  (root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)),
  (current : Int, links : List (Int, List Int, List Int), allowed : List Int, denied : List Int)
) -> SearchView
  valid is links fold true { ok, entry } ok and (valid-symbol? ((rows, limit, links), entry))
  valid
    false then UnknownView
    true then SearchHere (Tree (root-id, limit, rows), current, links, allowed, denied)

search-base is fn (
  (tree : Namespace, current : Int), (links : List (Int, List Int, List Int), allowed : List Int, denied : List Int)
) -> SearchView
  tree
    InvalidTree then UnknownView
    Tree data then search-index (data, (current, links, allowed, denied))

search-state is fn (
  state : WorkingDirectory, reports : (List (Int, List Int, List Int), List Int, List Int)
) -> SearchView
  state
    NoDirectory then UnknownView
    AtDirectory data then search-base (data, reports)

pub namespace-search-view is fn (
  (state : WorkingDirectory, links : Optional List (Int, List Int, List Int)),
  (allowed : List Int, denied : List Int)
) -> SearchView
  links
    None then UnknownView
    Some entries then search-state (state, (entries, allowed, denied))

# TK-VFS-LOCAL-SEARCH-001. A failed cwd selection leaves the old
# directory in place. Never use that state for a new search.
search-directory is fn (change : DirectoryChange) -> WorkingDirectory
  cwd-result change
    LocalObject id then cwd-state change
    ExternalDirectory id then cwd-state change
    otherwise NoDirectory

pub namespace-search-snapshot is fn (
  view : Record (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, cwd : Optional Int, links : Optional List (Int, List Int, List Int), allowed : List Int, denied : List Int)
) -> SearchView
  tree is namespace-tree (view rows, view limit)
  change is cwd-resolved (cwd-root tree, view cwd)
  namespace-search-view ((search-directory change, view links), (view allowed, view denied))

# One pass stops at the first link. Keep only the length of the
# untouched suffix. In particular its leading slash must survive.
SearchStep is Union
  Visiting : Walk
  Following : (Int, List Int, Int)
  Concluded : FileSearch

SearchPass is Union
  SearchFrom : (Int, List Int, Int)
  SearchDone : FileSearch

follow-entry is fn ((parent : Int, key : List Int, text : List Int), suffix : Int) -> SearchStep
  Following (parent, text, suffix)

missing-child is fn (
  links : List (Int, List Int, List Int), (id : Int, key : List Int, suffix : Int)
) -> SearchStep
  choices is links select { (p, k, t) } (id = p) and (key = k)
  first choices
    None then Concluded NameAbsent
    Some row then follow-entry (row, suffix)

finish-component is fn (
  (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), links : List (Int, List Int, List Int)),
  (id : Int, key : List Int, suffix : Int)
) -> SearchStep
  result is finish-key (rows, (id, key))
  result
    MissingName then missing-child (links, (id, key, suffix))
    otherwise continue-component (rows, (result, suffix))

continue-component is fn (
  rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), (result : NameResult, suffix : Int)
) -> SearchStep
  suffix = 0
    true then Visiting (Stopped result)
    false then Visiting (separator (rows, result))

search-right is fn ((allowed : Boolean, denied : Boolean), next : Walk) -> SearchStep
  allowed = denied
    true then Concluded UnknownSearch
    false then search-allowed (allowed, next)

search-allowed is fn (allowed : Boolean, next : Walk) -> SearchStep
  allowed
    true then Visiting next
    false then Concluded DirectoryDenied

search-key is fn (
  (id : Int, key : List Int),
  (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, links : List (Int, List Int, List Int), allowed : List Int, denied : List Int, byte : Int)
) -> SearchStep
  byte = 47
    true then finish-component ((rows, links), (id, key, 1))
    false then search-extend ((allowed, denied, limit), (id, key, byte))

search-extend is fn (
  (allowed : List Int, denied : List Int, limit : Int), (id : Int, key : List Int, byte : Int)
) -> SearchStep
  next is extend-key ((id, key), (byte, limit))
  empty? key
    true then search-right ((allowed contains-entry id, denied contains-entry id), next)
    false then Visiting next

search-byte is fn (
  (walk : Walk, byte : Int),
  (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, links : List (Int, List Int, List Int), allowed : List Int, denied : List Int)
) -> SearchStep
  walk
    Reading key then search-key (key, (rows, limit, links, allowed, denied, byte))
    Stopped result then Visiting (keep-result (result, byte))

skip-suffix is fn ((parent : Int, text : List Int, count : Int)) -> SearchStep
  Following (parent, text, count + 1)

search-next is fn (
  (step : SearchStep, byte : Int),
  index : (List (Int, Int, List Int, Boolean, Boolean, Int, Int), Int, List (Int, List Int, List Int), List Int, List Int)
) -> SearchStep
  step
    Concluded result then step
    Following pending then skip-suffix pending
    Visiting walk then search-byte ((walk, byte), index)

search-object-kind is fn ((id : Int, directory : Boolean, size : Int, mode : Int)) -> FileSearch
  directory
    true then FoundDirectory
    false then FoundFile (id, size, mode)

search-kind is fn ((id : Int, directory : Boolean, size : Int, mode : Int, links : Int)) -> FileSearch
  search-object-kind (id, directory, size, mode)

search-local is fn (tree : Namespace, result : NameResult) -> FileSearch
  namespace-metadata (tree, result)
    None then UnknownSearch
    Some facts then search-kind facts

search-elsewhere is fn ((owner : Int, suffix : List Int), remaining : Int) -> FileSearch
  OtherOwner (owner, suffix, remaining)

search-result is fn ((tree : Namespace, remaining : Int), result : NameResult) -> FileSearch
  result
    LocalObject id then search-local (tree, result)
    ExternalDirectory id then FoundDirectory
    ExternalPath pair then search-elsewhere (pair, remaining)
    ComponentTooLong then LongComponent
    MissingName then NameAbsent
    NotDirectory then DirectoryRequired
    otherwise UnknownSearch

search-end is fn (
  (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), links : List (Int, List Int, List Int)),
  (id : Int, key : List Int)
) -> SearchStep
  finish-component ((rows, links), (id, key, 0))

search-last is fn (
  walk : Walk,
  index : (List (Int, Int, List Int, Boolean, Boolean, Int, Int), List (Int, List Int, List Int))
) -> SearchStep
  walk
    Reading key then search-end (index, key)
    Stopped result then Visiting walk

end-pass is fn (
  step : SearchStep,
  index : (List (Int, Int, List Int, Boolean, Boolean, Int, Int), List (Int, List Int, List Int))
) -> SearchStep
  step
    Visiting walk then search-last (walk, index)
    otherwise step

search-resume is fn (
  (parent : Int, text : List Int, count : Int), (bytes : List Int, remaining : Int)
) -> SearchPass
  size : Int is entry-count bytes
  suffix is bytes select-index ((size - count) .. size)
  remaining > 0
    true then SearchFrom (parent, text concat suffix, remaining - 1)
    false then SearchDone TooManyLinks

search-finish is fn (walk : Walk, (tree : Namespace, remaining : Int)) -> SearchPass
  walk
    Stopped result then SearchDone (search-result ((tree, remaining), result))
    otherwise SearchDone UnknownSearch

search-outcome is fn (
  step : SearchStep, (tree : Namespace, bytes : List Int, remaining : Int)
) -> SearchPass
  step
    Concluded result then SearchDone result
    Following pending then search-resume (pending, (bytes, remaining))
    Visiting walk then search-finish (walk, (tree, remaining))

search-one is fn (
  (root-id : Int, limit : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int)),
  (current : Int, path : List Int, remaining : Int, links : List (Int, List Int, List Int), allowed : List Int, denied : List Int)
) -> SearchPass
  start is checked-start ((rows, root-id), (Some current, path))
  index is (rows, limit, links, allowed, denied)
  final is path fold (Visiting start) { step, byte } search-next ((step, byte), index)
  search-outcome (end-pass (final, (rows, links)), (Tree (root-id, limit, rows), path, remaining))

search-at is fn (
  (current : Int, path : List Int, remaining : Int),
  (tree : Namespace, links : List (Int, List Int, List Int), allowed : List Int, denied : List Int)
) -> SearchPass
  tree
    InvalidTree then SearchDone UnknownSearch
    Tree data then search-one (data, (current, path, remaining, links, allowed, denied))

search-pass is fn (
  pass : SearchPass,
  (tree : Namespace, links : List (Int, List Int, List Int), allowed : List Int, denied : List Int)
) -> SearchPass
  pass
    SearchDone result then pass
    SearchFrom input then search-at (input, (tree, links, allowed, denied))

# Each restart consumes a link. One final pass can still find the file
# when the last unit has just been used.
search-all is fn (
  (tree : Namespace, current : Int, links : List (Int, List Int, List Int), allowed : List Int, denied : List Int),
  (path : List Int, budget : Int)
) -> FileSearch
  passes is collect (0 iterate ({ i } i + 1) take-while ({ i } i <= budget))
  initial is SearchFrom (current, path, budget)
  final is passes fold initial { state, n } search-pass (state, (tree, links, allowed, denied))
  final
    SearchDone result then result
    otherwise UnknownSearch

pub namespace-search-file is fn (view : SearchView, (path : List Int, budget : Int)) -> FileSearch
  view
    UnknownView then UnknownSearch
    SearchHere data then search-all (data, (path, budget))

# The caller supplies its error numbers and the two identities that
# qualify the name. Keep the original spelling even after link expansion.
search-name is fn ((object : Int, version : Int, name : List Int)) -> List Int
  name

search-report is fn (
  result : FileSearch,
  request : Record (origin : Optional (Int, Int, List Int), budget : Int, denied : Int, missing : Int, not-directory : Int, too-long : Int, loop-code : Int, directory : Int)
) -> Record (origin : Optional (Int, Int, List Int), selected : Optional (Int, Int, Int), error : Optional Int)
  unselected : Optional (Int, Int, Int) is None
  absent : Optional Int is None
  report is (origin is request origin, selected is unselected, error is absent)
  result
    DirectoryDenied then report with (error is Some (request denied))
    NameAbsent then report with (error is Some (request missing))
    LongComponent then report with (error is Some (request too-long))
    DirectoryRequired then report with (error is Some (request not-directory))
    TooManyLinks then report with (error is Some (request loop-code))
    FoundDirectory then report with (error is Some (request directory))
    FoundFile facts then report with (selected is Some facts)
    otherwise report

# Finish extracting the spelling before walking. Translate the result
# only after the walk returns, without keeping helper frames in it.
pub namespace-search-report is fn (
  view : SearchView,
  request : Record (origin : Optional (Int, Int, List Int), budget : Int, denied : Int, missing : Int, not-directory : Int, too-long : Int, loop-code : Int, directory : Int)
) -> Record (origin : Optional (Int, Int, List Int), selected : Optional (Int, Int, Int), error : Optional Int)
  request origin
    None then search-report (UnknownSearch, request)
    Some key then search-report (namespace-search-file (view, (search-name key, request budget)), request)

# TK-DEC-568. A mounted file search retains the original name and
# permission snapshot even when a link returns to the process root.
pub FileLookup is Union
  NoFileLookup
  SearchingFile : (SearchView, (Int, Int, List Int), Int, FileSearch)

start-file-lookup is fn (
  (view : SearchView, budget : Int), (owner : Int, serial : Int, path : List Int)
) -> FileLookup
  ((owner > 0) and (serial > 0)) and (budget >= 0)
    false then NoFileLookup
    true then SearchingFile (view, (owner, serial, path), budget, namespace-search-file (view, (path, budget)))

pub namespace-begin-search is fn (
  view : SearchView, (origin : Optional (Int, Int, List Int), budget : Int)
) -> FileLookup
  origin
    None then NoFileLookup
    Some key then start-file-lookup ((view, budget), key)

search-query is fn ((owner : Int, path : List Int, left : Int)) -> (Int, List Int, Boolean, Int)
  (owner, path, true, left)

lookup-delegation is fn (
  (view : SearchView, origin : (Int, Int, List Int), budget : Int, result : FileSearch)
) -> Optional (Int, List Int, Boolean, Int)
  absent : Optional (Int, List Int, Boolean, Int) is None
  result
    OtherOwner fields then Some (search-query fields)
    otherwise absent

pub namespace-search-delegation is fn (lookup : FileLookup) -> Optional (Int, List Int, Boolean, Int)
  absent : Optional (Int, List Int, Boolean, Int) is None
  lookup
    NoFileLookup then absent
    SearchingFile fields then lookup-delegation fields

search-replacement is fn (
  (view : SearchView, owner : Int, left : Int), bytes : List Int
) -> FileSearch
  relative-name? bytes
    true then OtherOwner (owner, bytes, left)
    false then namespace-search-file (view, (bytes, left))

search-link-reply is fn (
  (view : SearchView, owner : Int, path : List Int, left : Int),
  (returned : (Int, List Int, Boolean, Int), text : List Int, tail : List Int)
) -> FileSearch
  expected is (owner, path, true, left)
  matches is (left > 0) and (returned = expected)
  matches and (valid-link-reply? (true, (path, text, tail)))
    false then UnknownSearch
    true then search-replacement ((view, owner, left - 1), text concat tail)

search-link-step is fn (
  (owner : Int, path : List Int, left : Int),
  (view : SearchView, reply : Optional ((Int, List Int, Boolean, Int), List Int, List Int))
) -> FileSearch
  reply
    None then UnknownSearch
    Some fields then search-link-reply ((view, owner, path, left), fields)

resume-file-lookup is fn (
  (view : SearchView, origin : (Int, Int, List Int), budget : Int, result : FileSearch),
  reply : Optional ((Int, List Int, Boolean, Int), List Int, List Int)
) -> FileLookup
  result
    OtherOwner fields then SearchingFile (view, origin, budget, search-link-step (fields, (view, reply)))
    otherwise NoFileLookup

pub namespace-resume-search is fn (
  lookup : FileLookup, reply : Optional ((Int, List Int, Boolean, Int), List Int, List Int)
) -> FileLookup
  lookup
    NoFileLookup then NoFileLookup
    SearchingFile fields then resume-file-lookup (fields, reply)

current-search is fn (
  (view : SearchView, origin : (Int, Int, List Int), budget : Int, result : FileSearch),
  (expected : (Int, Int, List Int), initial : Int)
) -> FileSearch
  (origin = expected) and (budget = initial)
    true then result
    false then UnknownSearch

lookup-result is fn (
  lookup : FileLookup, (origin : (Int, Int, List Int), initial : Int)
) -> FileSearch
  lookup
    NoFileLookup then UnknownSearch
    SearchingFile fields then current-search (fields, (origin, initial))

pub namespace-end-search is fn (
  lookup : FileLookup,
  request : Record (origin : Optional (Int, Int, List Int), budget : Int, denied : Int, missing : Int, not-directory : Int, too-long : Int, loop-code : Int, directory : Int)
) -> Record (origin : Optional (Int, Int, List Int), selected : Optional (Int, Int, Int), error : Optional Int)
  request origin
    None then search-report (UnknownSearch, request)
    Some key then search-report (lookup-result (lookup, (key, request budget)), request)

# TK-DEC-569. A mount's object mapping cannot shadow a local object
# or another mount point. The owner pins identities across mounts.
unassigned-object? is fn (
  (tree : Namespace, current : Int, links : List (Int, List Int, List Int), allowed : List Int, denied : List Int),
  object : Int
) -> Boolean
  namespace-object (tree, Some object)
    InvalidBase then true
    otherwise false

mounted-object? is fn (view : SearchView, object : Int) -> Boolean
  view
    UnknownView then false
    SearchHere fields then (object > 0) and (unassigned-object? (fields, object))

pending-search? is fn (result : FileSearch, query : (Int, List Int, Boolean, Int)) -> Boolean
  result
    OtherOwner fields then (search-query fields) = query
    otherwise false

same-search-origin? is fn (origin : (Int, Int, List Int), returned : Optional (Int, Int, List Int)) -> Boolean
  returned
    None then false
    Some key then origin = key

select-search-member is fn (
  (view : SearchView, origin : (Int, Int, List Int), budget : Int, pending : FileSearch),
  (returned : Optional (Int, Int, List Int), query : (Int, List Int, Boolean, Int), object : Int, directory : Boolean, size : Int, mode : Int)
) -> FileLookup
  matching is (same-search-origin? (origin, returned)) and (pending-search? (pending, query))
  metadata is (size >= 0) and ((mode >= 0) and (mode < 4096))
  matching and (metadata and (mounted-object? (view, object)))
    false then NoFileLookup
    true then SearchingFile (view, origin, budget, search-object-kind (object, directory, size, mode))

search-member-reply is fn (
  (view : SearchView, origin : (Int, Int, List Int), budget : Int, pending : FileSearch),
  reply : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Boolean, Int, Int)
) -> FileLookup
  reply
    None then NoFileLookup
    Some fields then select-search-member ((view, origin, budget, pending), fields)

pub namespace-select-search is fn (
  lookup : FileLookup,
  reply : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Boolean, Int, Int)
) -> FileLookup
  lookup
    NoFileLookup then NoFileLookup
    SearchingFile fields then search-member-reply (fields, reply)

# TK-DEC-603. A mount's suffix and remaining budget can change while
# the submitted name and starting allowance stay the same.
search-request is fn (
  (view : SearchView, origin : (Int, Int, List Int), budget : Int, result : FileSearch)
) -> Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))
  absent : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)) is None
  result
    OtherOwner fields then Some (Some origin, budget, search-query fields)
    otherwise absent

pub namespace-search-request is fn (
  lookup : FileLookup
) -> Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))
  absent : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)) is None
  lookup
    NoFileLookup then absent
    SearchingFile fields then search-request fields

search-failure is fn (
  (owner : Int, suffix : List Int, follow : Boolean, left : Int),
  (missing : Boolean, required : Boolean, exhausted : Boolean)
) -> FileSearch
  missing and (not (required or exhausted))
    true then NameAbsent
    false then search-obstruction ((missing, required, exhausted), left)

search-obstruction is fn ((missing : Boolean, required : Boolean, exhausted : Boolean), left : Int) -> FileSearch
  required and (not (missing or exhausted))
    true then DirectoryRequired
    false then exhausted-search (exhausted and (not (missing or required)), left)

exhausted-search is fn (exhausted : Boolean, left : Int) -> FileSearch
  exhausted and (left = 0)
    true then TooManyLinks
    false then UnknownSearch

checked-search-failure is fn (
  (view : SearchView, origin : (Int, Int, List Int), budget : Int, result : FileSearch),
  report : Record (request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)), missing : Boolean, not-directory : Boolean, exhausted : Boolean)
) -> FileLookup
  report request
    None then NoFileLookup
    Some key then match-search-failure ((view, origin, budget, result, report missing, report not-directory, report exhausted), key)

match-search-failure is fn (
  (view : SearchView, origin : (Int, Int, List Int), budget : Int, result : FileSearch, missing : Boolean, required : Boolean, exhausted : Boolean),
  (returned : Optional (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int))
) -> FileLookup
  ((same-search-origin? (origin, returned)) and (budget = initial)) and (pending-search? (result, query))
    false then NoFileLookup
    true then SearchingFile (view, origin, budget, search-failure (query, (missing, required, exhausted)))

pub namespace-fail-search is fn (
  lookup : FileLookup,
  report : Record (request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)), missing : Boolean, not-directory : Boolean, exhausted : Boolean)
) -> FileLookup
  lookup
    NoFileLookup then NoFileLookup
    SearchingFile fields then checked-search-failure (fields, report)
