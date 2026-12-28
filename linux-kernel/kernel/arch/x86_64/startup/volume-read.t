use language (version is v0.1)
use library board (version is v0.1)
use library filesystems (version is v0.1)
use library startup (version is v0.1)
use library transport (version is v0.1)

# TK-DEC-861. Use the same observation for the delivery and request
# within one transition. The board independently checks the grant.
access-for is fn (
  (pending : (Pending : Type), observed : (Observation : Type)),
  (volume : (Volume : Type), storage : (Storage : Type))
) -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  request is filesystems ext4-vfs delivery-request (pending, observed)
  board q35-storage volume-access ((volume, storage), request)

# TK-DEC-858. Keep the delivery intact from admission to completion.
pub access is fn (
  pending : (Pending : Type),
  (volume : (Volume : Type), storage : (Storage : Type), mount : Int)
) -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  observed is (mount, board q35-storage current-volume (volume, storage))
  access-for ((pending, observed), (volume, storage))

pub recheck is fn (
  (reader : (Reader : Type), admitted : (Access : Type)),
  (pending : (Pending : Type), volume : (Volume : Type), storage : (Storage : Type), mount : Int)
) -> Reader
  current is access (pending, (volume, storage, mount))
  transport virtio-block installed-recheck ((reader, admitted), current)

# TK-DEC-860. Keep the transport successor even on loss of the file.
pub accept is fn (
  (pending : (Pending : Type), session : (Session : Type), receipt : (Receipt : Type)),
  (volume : (Volume : Type), storage : (Storage : Type), mount : Int)
) -> (Pending, Session)
  observed is (mount, board q35-storage current-volume (volume, storage))
  current is access-for ((pending, observed), (volume, storage))
  retained is filesystems ext4-vfs recheck-delivery (pending, observed)
  next is transport virtio-block session-return ((session, receipt), current)
  (retained, next)

pub complete is fn (
  (pending : (Pending : Type), held : (Handoff : Type)),
  (volume : (Volume : Type), storage : (Storage : Type), mount : Int)
) -> (Pending, Handoff)
  observed is (mount, board q35-storage current-volume (volume, storage))
  current is access-for ((pending, observed), (volume, storage))
  checked is transport virtio-block installed-release (held, current)
  transport virtio-block handoff-terminal? checked
    false then (filesystems ext4-vfs recheck-delivery (pending, observed), checked)
    true then (filesystems ext4-vfs return-delivery (pending, (observed, transport virtio-block handoff-report checked)), transport virtio-block handoff-consumed checked)

pub copy-offer is fn (
  (table : (Table : Type), files : (Files : Type), delivery : (Delivery : Type)),
  (volume : (Volume : Type), storage : (Storage : Type), mount : Int)
) -> Optional (Int, List Int)
  observed is (mount, board q35-storage current-volume (volume, storage))
  startup mounted-read offer ((table, files, observed), delivery)

pub publish is fn (
  (table : (Table : Type), files : (Files : Type), receipt : Optional (Int, List Int), delivery : (Delivery : Type)),
  (volume : (Volume : Type), storage : (Storage : Type), mount : Int)
) -> (Files, Optional Int)
  observed is (mount, board q35-storage current-volume (volume, storage))
  startup mounted-read finish ((table, files, receipt, observed), delivery)
