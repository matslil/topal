use language (version is v0.1)

inferred is (age is 36)
explicit is (age : Int is 36)
person is (name : String is "Ada", age is explicit age, active : Boolean is true)
changed is person with (age is person age + 1)
(inferred age, explicit age, changed name, changed age, changed active)
