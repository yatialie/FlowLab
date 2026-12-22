from inspect_take import inputs, D, np
from UI07.evidence import contacts, candidates
import json

data, aux, a, b, m, f = inputs()
x = candidates(data, a, b, m, f)
print("candidates", len(x))
events = contacts(data, a, aux, b, m, f)
(D / "events.json").write_text(json.dumps(events, indent=2))
from collections import Counter

print(Counter((e["h"], e["u"], e["k"], e["v"]) for e in events))
for i in np.unique([r[0] for r in x if r[1] != r[3]]):
    print(
        i,
        [
            (e["u"], e["v"], *(None if e[z] is None else round(e[z], 1) for z in ("a", "b", "gap")))
            for e in events
            if e["t"] == i and e["h"] != e["k"]
        ],
    )
