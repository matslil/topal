#!/usr/bin/env topal
use language (version is v0.1)
# A repeated decomposed accent and a joined emoji have different
# Character and Unicode scalar counts. Preserve the original sequence.
text is "á👩‍🔬á"
clusters is collect (characters text)
scalars is unicode-scalar-characters text
blank is collect (characters "")
(entry-count clusters, entry-count scalars, clusters, scalars, blank)
