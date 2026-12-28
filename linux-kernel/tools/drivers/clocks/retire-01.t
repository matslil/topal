use language (version is v0.1)
use library fixtures (version is v0.1)
use library drivers (version is v0.1)
use library std (version is v0.1)

# Explicitly select the registry's text and integer parsing modules
# for TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001.
lines is std text lines
parse-int is std parse int

run is drivers fixed-clock-registry solve
history is fixtures clock-orders single
(run (history (0, 1, 2, 3)), run (history (0, 1, 3, 2)))
