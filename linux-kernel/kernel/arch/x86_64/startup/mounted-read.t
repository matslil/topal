use language (version is v0.1)
use library filesystems (version is v0.1)
use library vfs (version is v0.1)

# TK-DEC-850/853. Check the issuing assignment and the current
# collection independently at copy and return.
pub offer is fn (
  (table : (Table : Type), files : (Files : Type), current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  delivery : (Delivery : Type)
) -> Optional (Int, List Int)
  view is filesystems ext4-vfs delivery-view (delivery, current)
  vfs range-read provider-offer ((table, files), view)

pub finish is fn (
  (table : (Table : Type), files : (Files : Type), receipt : Optional (Int, List Int), current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  delivery : (Delivery : Type)
) -> (Files, Optional Int)
  view is filesystems ext4-vfs delivery-view (delivery, current)
  vfs range-read provider-finish ((table, files, receipt), view)
