use language (version is v0.1)
use library std (version is v0.1)

application is std test application
application ("linux-kernel/kernel/drivers/acquisitions.t",
  ("linux-kernel/tools/tests/drivers/transfer.input.txt",
   "linux-kernel/tools/tests/drivers/transfer.expected.txt"))
