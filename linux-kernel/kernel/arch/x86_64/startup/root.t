use language (version is v0.1)
use library board (version is v0.1)
use library filesystems (version is v0.1)
use library transport (version is v0.1)

# TK-DEC-760/815. Keep the original reservation with the filesystem.
# The board also checks the actual byte range against its current grant.
pub preparation-access is fn (
  state : (Preparation : Type), (volume : (Volume : Type), storage : (Storage : Type))
) -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  current is board q35-storage current-volume (volume, storage)
  request is filesystems ext4 selected-root-request (state, current)
  board q35-storage volume-access ((volume, storage), request)

# TK-DEC-834. Keep the board and filesystem values opaque here.
# Their defining modules check each concrete argument.
pub submit-renewal is fn (
  (orders : (Orders : Type), volume : (Volume : Type), storage : (Storage : Type)),
  plan : (Renewal : Type)
) -> Orders
  order is filesystems ext4 root-renewal-order plan
  board q35-storage order-volume ((orders, volume, storage), order)

# Use one observation for lookup ownership and transport admission.
pub lookup-access is fn (
  (volume : (Volume : Type), storage : (Storage : Type)),
  (issue : (Issue : Type), mount : Int)
) -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  current is board q35-storage current-volume (volume, storage)
  request is filesystems ext4 root-issue-request (issue, (mount, current))
  board q35-storage volume-access ((volume, storage), request)

# TK-DEC-835. The mount may have moved on since this file was opened.
pub submit-file-renewal is fn (
  (orders : (Orders : Type), volume : (Volume : Type), storage : (Storage : Type)),
  plan : (FileRenewal : Type)
) -> Orders
  order is filesystems ext4 root-file-renewal-order plan
  board q35-storage order-volume ((orders, volume, storage), order)

pub file-access is fn (
  (volume : (Volume : Type), storage : (Storage : Type)),
  (read : (Read : Type), mount : Int)
) -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  current is board q35-storage current-volume (volume, storage)
  request is filesystems ext4 root-read-request (read, (mount, current))
  board q35-storage volume-access ((volume, storage), request)

# TK-DEC-837. Keep the reader and its original access pair together.
pub recheck-lookup is fn (
  (reader : (Reader : Type), retained : (Access : Type)),
  (volume : (Volume : Type), storage : (Storage : Type), issue : (Issue : Type), mount : Int)
) -> Reader
  current is lookup-access ((volume, storage), (issue, mount))
  transport virtio-block installed-recheck ((reader, retained), current)

pub recheck-file is fn (
  (reader : (Reader : Type), retained : (Access : Type)),
  (volume : (Volume : Type), storage : (Storage : Type), read : (Read : Type), mount : Int)
) -> Reader
  current is file-access ((volume, storage), (read, mount))
  transport virtio-block installed-recheck ((reader, retained), current)

# TK-DEC-841. Recheck a held result before consuming its report
# and port. Only a terminal handoff can release the successor.
pub release-lookup is fn (
  result : (Handoff : Type),
  (volume : (Volume : Type), storage : (Storage : Type), issue : (Issue : Type), mount : Int)
) -> Handoff
  current is lookup-access ((volume, storage), (issue, mount))
  transport virtio-block installed-release (result, current)

pub release-file is fn (
  result : (Handoff : Type),
  (volume : (Volume : Type), storage : (Storage : Type), read : (Read : Type), mount : Int)
) -> Handoff
  current is file-access ((volume, storage), (read, mount))
  transport virtio-block installed-release (result, current)

# TK-DEC-842. A withheld reply is not a storage failure. Still
# present the observation so ext4 can cancel a withdrawn assignment.
completion-report is fn (
  checked : (Handoff : Type)
) -> Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
  transport virtio-block handoff-terminal? checked
    false then (waiting is true, delivered is absent)
    true then transport virtio-block handoff-report checked

# A foreign handoff cannot fail a current read. Loss of the original
# grant cancels preparation even if the old handoff would have succeeded.
finish-preparation is fn (
  (state : (Preparation : Type), checked : (Handoff : Type)),
  (installed : (Installation : Type), request : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> Preparation
  request
    None then filesystems ext4 cancel-root-preparation state
    Some fields then filesystems ext4 root-preparation-return (state, completion-report checked)

pub complete-preparation is fn (
  result : (Handoff : Type),
  (volume : (Volume : Type), storage : (Storage : Type), state : (Preparation : Type))
) -> (Preparation, Handoff)
  current is preparation-access (state, (volume, storage))
  checked is transport virtio-block installed-release (result, current)
  (finish-preparation ((state, checked), current), checked)

pub complete-lookup is fn (
  result : (Handoff : Type),
  (volume : (Volume : Type), storage : (Storage : Type), issue : (Issue : Type), mount : Int)
) -> (Issue, Handoff)
  checked is release-lookup (result, (volume, storage, issue, mount))
  owner is (mount, board q35-storage current-volume (volume, storage))
  successor is filesystems ext4 root-issue-return ((issue, owner), completion-report checked)
  (successor, checked)

# TK-DEC-844. File bytes come only from the selected file window.
# A late reply cannot turn an outstanding VFS offer into another read.
pub complete-file is fn (
  result : (Handoff : Type),
  (volume : (Volume : Type), storage : (Storage : Type), read : (Read : Type), mount : Int)
) -> (Read, Handoff)
  checked is release-file (result, (volume, storage, read, mount))
  owner is (mount, board q35-storage current-volume (volume, storage))
  transport virtio-block handoff-terminal? checked
    false then (filesystems ext4 root-read-recheck (read, owner), checked)
    true then (filesystems ext4 root-read-return ((read, owner), transport virtio-block handoff-report checked), transport virtio-block handoff-consumed checked)
