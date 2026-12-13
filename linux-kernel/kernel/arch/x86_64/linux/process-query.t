use language (version is v0.1)
use library policy (version is v0.1)

# LK-X64-PROCESS-ID-001. Only IdentityNumber is a scalar to return.
# Another operation belongs to the rest of the dispatch table.
pub IdentityReply is Union
  InvalidSelectorWord
  OtherOperation
  MissingIdentity
  IdentityNumber : Int

IdentityField is Enum (ProcessField, ThreadField, ParentField)

extract is fn (field : IdentityField, (pid : Int, tid : Int, parent : Int)) -> IdentityReply
  field
    ProcessField then IdentityNumber pid
    ThreadField then IdentityNumber tid
    ParentField then IdentityNumber parent

read-field is fn (field : IdentityField, view : Record (active : Optional Int, live-child : Optional Int)) -> IdentityReply
  policy process-observations retained-ids view
    None then MissingIdentity
    Some ids then extract (field, ids)

# Preserve the distinction between the three operations even when a
# single-threaded process has equal process and thread IDs.
select-field is fn (number : Nat, view : Record (active : Optional Int, live-child : Optional Int)) -> IdentityReply
  policy static-linux-dispatch-v6 select-operation number
    ProcessId then read-field (ProcessField, view)
    ThreadId then read-field (ThreadField, view)
    ParentId then read-field (ParentField, view)
    otherwise OtherOperation

pub query-identity is fn (word : Int, view : Record (active : Optional Int, live-child : Optional Int)) -> IdentityReply
  (word >= 0) and (word < 18446744073709551616)
    false then InvalidSelectorWord
    true then select-field (Nat (word % 4294967296), view)
