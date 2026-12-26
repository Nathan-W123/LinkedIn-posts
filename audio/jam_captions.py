"""python3 audio/jam_captions.py KIT_OUT_JAM/beats.json -> audio/beats-jam.json
The kit reads a hyphen as a pause, so the voice script says "take up lever"; the caption gets its hyphen back here."""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); d = json.load(open(sys.argv[1])); C = d["captions"]
for a, b in zip(C, C[1:]):
    if a["text"].endswith(" take") and b["text"].startswith("up "):
        a["text"] += "-up"; b["text"] = b["text"][3:]; a["end"] = b["start"] = round(b["start"] + .15, 2)
json.dump(d, open(f"{H}/beats-jam.json", "w"), indent=1)
