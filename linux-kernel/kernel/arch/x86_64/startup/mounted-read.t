use language (version is v0.1)
use library filesystems (version is v0.1)
use library vfs (version is v0.1)

# TK-DEC-850. Retain the same delivery and collection through copy
# and return. Observe the assignment separately for each operation.
pub offer is fn (
  (table : (Table : Type), files : (Files : Type), current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  (held : (Held : Type), collection : (Collection : Type))
) -> Optional (Int, List Int)
  reply is filesystems ext4 root-collection-reply (collection, current)
  vfs range-read provider-offer ((table, files, reply), held)

pub finish is fn (
  (table : (Table : Type), files : (Files : Type), receipt : Optional (Int, List Int), current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  (held : (Held : Type), collection : (Collection : Type))
) -> (Files, Optional Int)
  reply is filesystems ext4 root-collection-reply (collection, current)
  vfs range-read provider-finish ((table, files, receipt, reply), held)
