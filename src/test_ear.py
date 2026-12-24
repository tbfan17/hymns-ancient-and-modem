"""Does the ear hear verse as verse, and prose as prose?"""
import json, sys
from ear import Ear
pron = __import__("2_pronounce")
VERSE = """Shall I compare thee to a summer's day
Thou art more lovely and more temperate
So long as men can breathe or eyes can see
So long lives this and this gives life to thee
When I do count the clock that tells the time
My mistress' eyes are nothing like the sun
I wandered lonely as a cloud today
The curfew tolls the knell of parting day
And leaves the world to darkness and to me
To be or not to be that is the question
If music be the food of love play on
Was this the face that launched a thousand ships
They also serve who only stand and wait""".split("\n")
PROSE = """The following options are available to users
Print the version number and then exit
This option is ignored for compatibility
Display information about running processes
Returns the number of bytes in the buffer today
Directory entries are sorted alphabetically
The answer to the question is no
But if you really need to know
It will not prompt more than twice a day
Each line of code should minimize entropy
It just does a big old bunch of guessing""".split("\n")
if __name__ == "__main__":
    words = {w.lower().strip("'") for l in VERSE + PROSE + ["they should people forget he doesn't want do again yes"] for w in l.split()}
    ear = Ear({w: s for w in words for s in [pron.sound(w)] if s})
    bad = [l for l in VERSE if not ear.scan([w.strip("'") for w in l.split()])]
    bad += [l for l in PROSE if ear.scan(l.split())]
    assert not bad, bad
    assert ear.scan("But if you really need to know".split(), feet=4)
    for l, feet in (("They should but people forget", 3), ("He doesn't want to do it again", 4), ("The answer to the question is yes", 4)):
        assert not ear.scan(l.split(), feet), l
    print(len(VERSE), "lines of verse accepted,", len(PROSE), "of prose rejected")
