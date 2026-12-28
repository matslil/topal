use language (version is v0.1)
use library std (version is v0.1)

application is std test application
application ("linux-kernel/kernel/drivers/acquisitions.t",
  ("linux-kernel/tools/tests/drivers/partial-release.input.txt",
   "linux-kernel/tools/tests/drivers/partial-release.expected.txt"))
