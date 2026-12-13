#!/usr/bin/env topal
use language (version is v0.1)

# Comments and blank lines keep the surrounding indentation.
Amount is Union
  EmptyAmount
  # A measured amount carries an integer.
  Measured : Int

total is fn (item : Amount) -> Int
  extra is 1
  # Continue the body at the same indentation.
  item
    Measured value then value + extra

    # A blank line can separate cases.
    EmptyAmount then extra

(total (Measured 41), total EmptyAmount)
