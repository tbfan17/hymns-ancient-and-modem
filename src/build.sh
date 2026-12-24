#!/bin/zsh
# Rebuild the carol from nothing but this Mac: its manual, its dictionary and its voices.
# usage: src/build.sh [work folder]      (about a minute)
set -e
cd ${0:a:h}
w=${1:-$(mktemp -d)}
w=${w:a}
mkdir -p $w/spoken $w/sound

python3 1_extract.py $w/sentences.tsv
python3 2_pronounce.py $w/sentences.tsv $w/sounds.json
python3 test_ear.py & python3 test_carol.py $w/sentences.tsv &
for feet in 3 4 5; do python3 3_scan.py $w/sentences.tsv $w/sounds.json $w/lines$feet.tsv $feet; done
wait

swiftc -O 4_speak.swift -o $w/speak
python3 -c '
import re
from carol import AMEN, WORDS, plain
for line, _ in WORDS + [AMEN]:
    print(re.sub(r"[^\w\x27 ]", "", plain(line)))' > $w/lines.txt
old=com.apple.speech.synthesis.voice new=com.apple.voice.compact
for who in "s $new.en-US.Samantha" "a $old.Kathy" "t $new.en-GB.Daniel" "b $old.Fred"; do
  $w/speak ${who#* } $w/spoken ${who%% *} < $w/lines.txt 2>/dev/null &
done
wait

python3 5_sing.py $w/spoken $w/sound/carol.wav $w/timing.json
python3 test_singing.py $w/sound/carol.wav $w/timing.json
for f in carol carol-{s,a,t,b,o}; do
  afconvert -f m4af -d aac@44100 -b $([[ $f = carol ]] && echo 192000 || echo 64000) $w/sound/$f.wav $w/sound/$f.m4a &
done
wait
python3 6_page.py $w/sentences.tsv $w/timing.json $w/sound $w/spoken
python3 7_publish.py $w/public
python3 test_singing.py $w/public/carol.wav $w/public/timing.json
cp $w/sound/carol.m4a "../We Want Our Tree to Look Like This.m4a"
echo "done; working files are in $w"
