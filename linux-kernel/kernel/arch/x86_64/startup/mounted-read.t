use language (version is v0.1)
use library filesystems (version is v0.1)
use library vfs (version is v0.1)

# TK-DEC-850/853. Check the issuing assignment and the current
# collection independently at copy and return.
pub offer is fn (
  (table : (Table : Type), files : (Files : Type), current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  (source : (Source : Type), held : (Held : Type), collection : (Collection : Type))
) -> Optional (Int, List Int)
  selected is filesystems ext4-vfs delivery-selection ((source, held), current)
  reply is filesystems ext4 root-collection-reply (collection, selected)
  vfs range-read provider-offer ((table, files, reply), held)

pub finish is fn (
  (table : (Table : Type), files : (Files : Type), receipt : Optional (Int, List Int), current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  (source : (Source : Type), held : (Held : Type), collection : (Collection : Type))
) -> (Files, Optional Int)
  selected is filesystems ext4-vfs delivery-selection ((source, held), current)
  reply is filesystems ext4 root-collection-reply (collection, selected)
  vfs range-read provider-finish ((table, files, receipt, reply), held)
