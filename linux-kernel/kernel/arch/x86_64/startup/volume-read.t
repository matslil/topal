use language (version is v0.1)
use library board (version is v0.1)
use library filesystems (version is v0.1)
use library transport (version is v0.1)

# TK-DEC-858. Keep the delivery intact from admission to completion.
# The current board observation governs both checks.
pub access is fn (
  pending : (Pending : Type),
  (volume : (Volume : Type), storage : (Storage : Type), mount : Int)
) -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  current is board q35-storage current-volume (volume, storage)
  request is filesystems ext4-vfs delivery-request (pending, (mount, current))
  board q35-storage volume-access ((volume, storage), request)

pub recheck is fn (
  (reader : (Reader : Type), admitted : (Access : Type)),
  (pending : (Pending : Type), volume : (Volume : Type), storage : (Storage : Type), mount : Int)
) -> Reader
  current is access (pending, (volume, storage, mount))
  transport virtio-block installed-recheck ((reader, admitted), current)

pub complete is fn (
  (pending : (Pending : Type), held : (Handoff : Type)),
  (volume : (Volume : Type), storage : (Storage : Type), mount : Int)
) -> (Pending, Handoff)
  observed is (mount, board q35-storage current-volume (volume, storage))
  current is access (pending, (volume, storage, mount))
  checked is transport virtio-block installed-release (held, current)
  transport virtio-block handoff-terminal? checked
    false then (filesystems ext4-vfs recheck-delivery (pending, observed), checked)
    true then (filesystems ext4-vfs return-delivery (pending, (observed, transport virtio-block handoff-report checked)), transport virtio-block handoff-consumed checked)
