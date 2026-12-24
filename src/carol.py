"""The carol: words found in the manual, set to WINCHESTER OLD (Este's Psalter, 1592), newly harmonised."""

# (verse line with syllables divided by "·", the page it comes from)
WORDS = [
    ("We want our tree to look like this:", "git-rebase(1)"),
    ("Ques·tion: so what's a tree?", "HTML::Tree::AboutTrees(3pm)"),
    ("That's prob·a·bly not what you want.", "DBI(3pm)"),
    ("Which would you rath·er see:", "Test::More(3pm)"),

    ("The bell rings if no match is found.", "csh(1)"),
    ("If they don't match, it dies.", "Moose::Cookbook::Meta::PrivateOrPublic_MethodMetaclass(3pm)"),
    ("This man·ual page is still con·fus·ing.", "sigvec(2)"),
    ("Does noth·ing oth·er·wise.", "text(ntcl)"),

    ("That could be done with one small change:", "Exporter(3pm)"),
    ("Now comes the clev·er bit.", "perlpacktut(1)"),
    ("And that was nev·er the in·tent.", "perlunicode(1)"),
    ("It looked right, did·n't it?", "Data::OptList(3pm)"),

    ("The loop will nev·er ter·mi·nate.", "DBM_Filter(3pm)"),
    ("This can be ver·y slow.", "Algorithm::DiffOld(3pm)"),
    ("But, if you real·ly need to know:", "HTML::Element::traverse(3pm)"),
    ("Don't get your hopes up though!", "Class::Method::Modifiers(3pm)"),

    ("(Please do be kind to the main·tain·ers.", "perlbug(1)"),
    ("There's noth·ing pub·lic here.", "Specio::Helpers(3pm)"),
    ("No good deed should re·main un·pun·ished!", "perlos2(1)"),
    ("I owe you all a beer.", "PPI(3pm)"),

    ("You've writ·ten your first use·ful test.", "Test::Tutorial(3pm)"),
    ("Our new tests pass, hoo·ray!", "perlhacktut(1)"),
    ("In fact, there's noth·ing more to know.", "XML::SAX::Exception(3pm)"),
    ("If leav·ing for the day:", "ncctl(1)"),
]

# One phrase per line of verse: (beats, soprano, alto, tenor, bass)
TUNE = [
    [(1, "F4", "C4", "A3", "F3"), (1.5, "A4", "F4", "C4", "F3"), (.5, "A4", "F4", "C4", "A3"), (1, "G4", "C4", "C4", "E3"),
     (1, "F4", "D4", "A3", "D3"), (1, "Bb4", "D4", "Bb3", "G3"), (1, "Bb4", "E4", "G3", "C3"), (2, "A4", "C4", "A3", "F3")],
    [(1, "G4", "E4", "C4", "C3"), (1, "A4", "F4", "C4", "F3"), (1, "C5", "E4", "C4", "A3"), (1, "C5", "F4", "A3", "D3"),
     (1, "B4", "D4", "G3", "G3"), (3, "C5", "E4", "G3", "C3")],
    [(1, "A4", "F4", "A3", "F3"), (1.5, "D5", "F4", "Bb3", "Bb2"), (.5, "C5", "F4", "C4", "A2"), (1, "Bb4", "G4", "D4", "G2"),
     (1, "A4", "F4", "C4", "A2"), (1, "G4", "E4", "C4", "C3"), (1, "F4", "D4", "A3", "D3"), (2, "E4", "C#4", "A3", "A2")],
    [(1, "A4", "C4", "A3", "F3"), (1, "G4", "E4", "C4", "C3"), (1, "F4", "D4", "A3", "D3"), (1, "F4", "D4", "Bb3", "Bb2"),
     (1, "E4", "C4", "G3", "C3"), (3, "F4", "C4", "A3", "F2")],
]

# "git commit --amen behaves as if you typed git commit --amend" -- gitcli(7)
AMEN = ("A·men", "gitcli(7)")
AMEN_TUNE = [(2, "F4", "D4", "Bb3", "Bb2"), (4, "F4", "C4", "A3", "F2")]


def syllables(line):
    return line.replace("·", " ").split()


def plain(line):
    return line.replace("·", "")


def midi(note):
    step = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[note[0]]
    return 12 * (int(note[-1]) + 1) + step + note.count("#") - note[1:-1].count("b")


def notes(line, phrase):
    """The phrase's notes, splitting the last one if the line has an extra unstressed syllable."""
    ns, extra = list(TUNE[phrase]), len(syllables(line)) - len(TUNE[phrase])
    if extra == 1:
        beats, *chord = ns[-1]
        ns[-1:] = [(beats - 1, *chord), (1, *chord)]
    return ns
