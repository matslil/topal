use language (version is v0.1)
use library drivers (version is v0.1)
use library std (version is v0.1)

# Explicitly select the registry's text and integer parsing modules
# for TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001.
lines is std text lines
parse-int is std parse int

run is drivers fixed-clock-registry solve

invalid is run "observe -1
publish -1 0
publish 0 -1
publish 1 18446744073709551616
publish 1 1 -1
publish 1 1 4294967296
observe 1
acquire 1 1 0
release 1 1 1 0
rate 1 1 1 0
retire 1 1
publish 1 7
acquire 1 1 -1
acquire 1 1 0"
invalid
