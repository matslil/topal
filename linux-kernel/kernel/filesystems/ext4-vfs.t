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

# TK-DEC-853/855. Keep the original assignment and file window.
# A replacement collection can issue an otherwise identical reply.
pub DeliverySource is Union
  NoDeliverySource
  AssignedDelivery : ((Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))

issued-window is fn (
  owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> DeliverySource
  request
    None then NoDeliverySource
    Some window then AssignedDelivery (owner, window)

pub delivery-source is fn (
  delivery : (Delivery : Type),
  (mount : Int, selected : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> DeliverySource
  selected
    None then NoDeliverySource
    Some volume then issued-window ((mount, volume), vfs immutable-file ranges-delivery-window delivery)

same-source? is fn (
  owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  (mount : Int, selected : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Boolean
  selected
    None then false
    Some volume then (mount > 0) and (owner = (mount, volume))

current-window? is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), window : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)),
  (delivery : (Delivery : Type), observed : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)))
) -> Boolean
  (same-source? (owner, observed)) and (vfs immutable-file ranges-for-window? (delivery, window))

current-source? is fn (
  (source : DeliverySource, delivery : (Delivery : Type)),
  observed : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Boolean
  source
    NoDeliverySource then false
    AssignedDelivery fields then current-window? (fields, (delivery, observed))

pub delivery-selection is fn (
  (source : DeliverySource, delivery : (Delivery : Type)),
  (mount : Int, selected : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  current-source? ((source, delivery), (mount, selected))
    false then (mount, absent)
    true then (mount, selected)

pub delivery-start is fn (
  (file : (File : Type), source : DeliverySource, delivery : (Delivery : Type)),
  (mount : Int, selected : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> ((File, (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))), Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  current-source? ((source, delivery), (mount, selected))
    false then ((file, (mount, missing)), absent)
    true then ((file, (mount, selected)), vfs immutable-file ranges-delivery-window delivery)

# TK-DEC-852. Carry the target invocation through the same exchange.
# A final delivery retains the proposal for the copy and return checks.
pub collect-delivery is fn (
  (source : DeliverySource, delivery : (Delivery : Type), offer : (Collection : Type)),
  observed : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> (DeliverySource, Delivery, Collection)
  current is delivery-selection ((source, delivery), observed)
  read is filesystems ext4 root-collection-read (offer, current)
  piece is filesystems ext4 root-read-piece (read, current)
  proposal is vfs immutable-file ranges-submit (delivery, piece)
  report is vfs immutable-file ranges-piece-report proposal
  result is filesystems ext4 root-read-collect ((read, current), report)
  reply is filesystems ext4 root-collection-reply (result, current)
  successor is vfs immutable-file ranges-continue (proposal, reply)
  (source, successor, result)
