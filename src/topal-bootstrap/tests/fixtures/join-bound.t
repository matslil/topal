use language (version is v0.1)
# TOPAL-BOOT-PROFILE-008. Double a linked String to check its
# length without first flattening the entire sequence.
solve is fn (source : String) -> String
  twice is source concat source
  four is twice concat twice
  eight is four concat four
  sixteen is eight concat eight
  thirty-two is sixteen concat sixteen
  sixty-four is thirty-two concat thirty-two
  result is sixty-four concat sixty-four
  result byte-count Utf8
    = 1 then "1"
    = 2 then "2"
    = 3 then "3"
    otherwise "many"
