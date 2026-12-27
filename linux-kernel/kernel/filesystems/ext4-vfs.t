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

# TK-DEC-853. Keep the original assignment across successive offers.
# A replacement collection can issue an otherwise identical reply.
pub DeliverySource is Union
  NoDeliverySource
  AssignedDelivery : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int))

pub delivery-source is fn (
  (mount : Int, selected : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> DeliverySource
  selected
    None then NoDeliverySource
    Some volume then AssignedDelivery (mount, volume)

same-source? is fn (
  owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  (mount : Int, selected : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Boolean
  selected
    None then false
    Some volume then (mount > 0) and (owner = (mount, volume))

current-source? is fn (
  source : DeliverySource, observed : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Boolean
  source
    NoDeliverySource then false
    AssignedDelivery owner then same-source? (owner, observed)

pub delivery-selection is fn (
  source : DeliverySource,
  (mount : Int, selected : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  current-source? (source, (mount, selected))
    false then (mount, absent)
    true then (mount, selected)

# TK-DEC-852. Carry the target invocation through the same exchange.
# A final delivery retains the proposal for the copy and return checks.
pub collect-delivery is fn (
  (source : DeliverySource, delivery : (Delivery : Type), offer : (Collection : Type)),
  observed : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> (DeliverySource, Delivery, Collection)
  current is delivery-selection (source, observed)
  read is filesystems ext4 root-collection-read (offer, current)
  piece is filesystems ext4 root-read-piece (read, current)
  proposal is vfs immutable-file ranges-submit (delivery, piece)
  report is vfs immutable-file ranges-piece-report proposal
  result is filesystems ext4 root-read-collect ((read, current), report)
  reply is filesystems ext4 root-collection-reply (result, current)
  successor is vfs immutable-file ranges-continue (proposal, reply)
  (source, successor, result)
