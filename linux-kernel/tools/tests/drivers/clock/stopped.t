use language (version is v0.1)
use library std (version is v0.1)

application is std test application
application ("linux-kernel/kernel/drivers/fixed-clock-registry.t",
  ("linux-kernel/tools/tests/drivers/clock/stopped.input.txt",
   "linux-kernel/tools/tests/drivers/clock/stopped.expected.txt"))
