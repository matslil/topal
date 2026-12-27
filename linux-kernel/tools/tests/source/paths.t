use language (version is v0.1)
use library std (version is v0.1)
# The first split follows LF. The second cuts through the assembly name.
application is std test application
application ("linux-kernel/tools/source/check.t",
  ("linux-kernel/tools/tests/source/paths.input.txt",
   "linux-kernel/tools/tests/source/paths.expected.txt"))
