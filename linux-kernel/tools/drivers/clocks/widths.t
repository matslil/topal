use language (version is v0.1)
use library drivers (version is v0.1)
use library std (version is v0.1)

# Explicitly select the registry's text and integer parsing modules
# for TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001.
lines is std text lines
parse-int is std parse int

run is drivers fixed-clock-registry solve

widths is run "observe 0
publish 0 0
publish 0 42 100
acquire 1 1 0
rate 1 1 1 0
publish 7 18446744073709551615 4294967295
acquire 2 1 0
rate 2 1 2 0
publish 8 4294967303 0
acquire 3 1 6
rate 3 1 3 6"
widths
