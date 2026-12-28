use language (version is v0.1)
use library drivers (version is v0.1)
use library std (version is v0.1)

# Explicitly select the registry's text and integer parsing modules
# for TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001.
lines is std text lines
parse-int is std parse int

run is drivers fixed-clock-registry solve

outstanding is run "publish 5 0 0
publish 9 4294967303
acquire 1 1 0
acquire 2 1 8
retire 2 1
shutdown
observe 5
publish 7 12
acquire 1 1 0
retire 1 1
shutdown extra
release 1 1 1 8
release 1 1 2 0
release 1 2 1 0
rate 3 1 2 8
rate 1 1 1 -1
shutdown
rate 1 1 1 0
release 1 1 1 0
release 1 1 1 0
publish 5 333
shutdown
rate 2 1 2 8
release 2 1 2 8
rate 2 1 2 8
shutdown"
outstanding
