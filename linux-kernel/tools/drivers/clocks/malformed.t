use language (version is v0.1)
use library drivers (version is v0.1)
use library std (version is v0.1)

# Explicitly select the registry's text and integer parsing modules
# for TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001.
lines is std text lines
parse-int is std parse int

run is drivers fixed-clock-registry solve

# The first line holds two spaces. The final line is empty.
malformed is run ("  " concat "
publish 11 123
unknown
unknown 7
publish 2
acquire 1 1
retire 1 1 1
observe 2 7
release 1 1 1
rate 1 1 1 0 3
publish 12 456 bad
acquire 1 unexpected 1 3
observe 12
acquire 1 1 3
rate 1 1 1 3
")
malformed
