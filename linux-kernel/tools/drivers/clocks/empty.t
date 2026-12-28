use language (version is v0.1)
use library drivers (version is v0.1)
use library std (version is v0.1)

# Explicitly select the registry's text and integer parsing modules
# for TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001.
lines is std text lines
parse-int is std parse int

run is drivers fixed-clock-registry solve

# TK-DRIVER-CLOCK-SHUTDOWN-001. The second run must be independent
# of the board that was already stopped by the first.
unused is run "shutdown
shutdown
publish 1 77
observe 1
shutdown 1
shutdown"
published is run "publish 0 0
shutdown 0
shutdown bad
observe 0
shutdown
acquire 1 1 0
retire 1 1
rate 1 1 1 0
release 1 1 1 0
shutdown"
(unused, published)
