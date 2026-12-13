use language (version is v0.1)

# TK-X64-EXEC-AUXILIARY-001. All offsets are relative to the entry
# boundary of the bounded replacement stack. These are ABI values.
pub regions is fn () -> Record (base : Int, arguments : Int, environment : Int, platform : Int, random : Int, filename : Int, limit : Int)
  (base is 8386560, arguments is 544, environment is 800, platform is 1824, random is 1840, filename is 1856, limit is 2048)

pub platform-name is fn () -> List Int
  empty : List Int is Empty
  name is (unicode-scalar-characters "x86_64") fold empty { result, c } result append (unicode-scalar-value c)
  name append 0

# The admitted static ELF, credentials and qemu64-v1 features supply
# scalar facts. Only the three payload references use the stack base.
pub auxiliary is fn () -> List (Int, Int)
  area is regions ()
  base is area base
  empty : List (Int, Int) is Empty
  page is empty append (6, 4096) append (9, 4875648)
  headers is page append (3, 4194368) append (4, 56) append (5, 11)
  program is headers append (31, base + (area filename))
  ids is program append (11, 0) append (12, 0) append (13, 0) append (14, 0)
  process is ids append (23, 0) append (17, 100)
  machine is process append (15, base + (area platform)) append (16, 395049981) append (26, 0)
  loader is machine append (7, 0) append (8, 0)
  loader append (25, base + (area random)) append (0, 0)

pub auxiliary-size is fn () -> Int
  (entry-count (auxiliary ())) * 16
