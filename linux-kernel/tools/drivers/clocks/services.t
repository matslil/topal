use language (version is v0.1)
use library drivers (version is v0.1)
use library std (version is v0.1)

# Explicitly select the registry's text and integer parsing modules
# for TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001.
lines is std text lines
parse-int is std parse int

run is drivers fixed-clock-registry solve

services is run "publish 71 5000
publish 2 6000
acquire 1 1 31
acquire 2 1 31
rate 2 1 1 31
release 1 1 2 31
rate 1 1 1 32
release 1 1 1 32
rate 1 1 1 31
retire 1 1
release 1 1 1 31
release 1 1 1 31
publish 71 7000
observe 2
rate 2 1 2 31
retire 1 2
observe 71
publish 71 8000
publish 22 9000"
services
