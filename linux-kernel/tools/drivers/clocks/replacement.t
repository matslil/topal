use language (version is v0.1)
use library drivers (version is v0.1)
use library std (version is v0.1)

# Explicitly select the registry's text and integer parsing modules
# for TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001.
lines is std text lines
parse-int is std parse int

run is drivers fixed-clock-registry solve

replacement is run "publish 20 1000 3
acquire 1 1 9
retire 1 1
observe 20
acquire 1 1 10
retire 1 1
publish 20 2000
rate 1 1 1 9
release 1 1 1 9
observe 20
acquire 1 1 10
rate 1 1 1 9
publish 20 2000
acquire 1 1 9
retire 1 1
rate 1 1 1 9
release 1 1 1 9
acquire 1 2 9
rate 1 2 1 9
rate 1 2 2 9"
replacement
