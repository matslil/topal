use language (version is v0.1)
use library board (version is v0.1)
use library filesystems (version is v0.1)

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
