use language (version is v0.1)
use library filesystems (version is v0.1)
use library vfs (version is v0.1)

# TK-DEC-845. The serialized owner supplies the current observation
# and a staged root-read-offer. Keep all intermediate receipts local.
pub collect-piece is fn (
  (call : (Call : Type), offer : (Collection : Type)),
  current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> (Call, Collection)
  read is filesystems ext4 root-collection-read (offer, current)
  piece is filesystems ext4 root-read-piece (read, current)
  proposal is vfs immutable-file range-provider-collect (call, piece)
  report is vfs immutable-file range-provider-report proposal
  result is filesystems ext4 root-read-collect ((read, current), report)
  reply is filesystems ext4 root-collection-reply (result, current)
  successor is vfs immutable-file range-provider-advance (proposal, reply)
  (successor, result)
