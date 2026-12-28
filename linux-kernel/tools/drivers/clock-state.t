use language (version is v0.1)
use library drivers (version is v0.1)

# TK-DEC-868. Build the state through the owner's public transitions.
# Ticket 7 belongs to consumer 0. Only its exact release may detach.
publish is drivers fixed-clock-registry publish-clock
acquire is drivers fixed-clock-registry acquire-clock
release is drivers fixed-clock-registry release-clock
retire is drivers fixed-clock-registry retire-clock
stop is drivers fixed-clock-registry stop-board
next is drivers fixed-clock-registry successor
initial is drivers fixed-clock-registry new-registry ()
description is (20, 1000, Some 0)
registered is publish (initial, description)

# Use six tickets on the first generation, then replace the service.
tickets is (Empty Int) append 1 append 2 append 3 append 4 append 5 append 6
issued is tickets fold (next registered) { state, ticket } next (acquire (state, (1, 1, 0)))
returned is tickets fold issued { state, ticket } next (release (state, (1, 1, ticket, 0)))
retired is retire (returned, (1, 1))
replaced is publish (next retired, description)
held is acquire (next replaced, (1, 2, 0))
closing is stop (next held)
refused is release (next closing, (1, 2, 7, 9))
done is release (next refused, (1, 2, 7, 0))
(registered, (closing, refused, done))
