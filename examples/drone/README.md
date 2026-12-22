# Example: a drone decision compiled from written rules

Five readings go in: battery voltage, tilt, link age, thrust and flight mode. One of four suggestions comes out:
`continue`, `hold`, `land` or `abort`. The model is 1,540 numbers, about 6 KB of weights, in one C header.

**The thresholds are placeholders for a demo.** They are not limits from a drone or battery maker. This example
returns a suggestion and controls nothing. Do not use it as a safety system or as the only stop on a real aircraft.

The project it comes from, with the web app and the agent, is at <https://drone.sparrowdecider.com>.

## Run it

```bash
pip install numpy sparrow-decider            # from the root of this repository
python examples/drone/check.py               # both models against the written rules
cc -std=c99 -O2 examples/drone/host_main.c -lm -o drone
echo "3.45 5 0.1 0.5 hover" | ./drone        # land 0.000000 0.001895 0.998105 0.000000
python examples/drone/compile_drone.py       # build the header again after you edit the rules
```

| File | What it holds |
|---|---|
| `rules.py` | The written rules, 27 hand-picked cases and a random state generator |
| `drone_safety.json` | The spec: readings, ranges and the question |
| `compile_drone.py` | Labels 120,000 sampled states with the rules, trains the network, writes C |
| `drone_decide.h` | The call to use from C. It returns -1 when a reading is missing |
| `generated/` | The header, the same weights for numpy, and the report |

## How closely it follows the rules

MEASURED on a computer, against `rules.py`. This checks the copy against its own rules. It does not show that the
rules are right for any drone.

| States | Compiled model | `sparrow-nano-robot-v1.2` |
|---|--:|--:|
| 27 hand-picked cases | 27 | 4 |
| 1,000 random states | 997 | 372 |
| 12,000 held-out states, half near a threshold | 11,958 (99.65%) | not run |

- On the 12,000 states, 9 answers were less severe than the rules and 33 were more severe.
- `sparrow-nano-robot` is a general model that never saw these thresholds. It answered `abort` for all 1,000 random
  states. That is why this decision is compiled.
- If your rules are this short and exact, plain if-statements are right every time. This example shows the compile path.
- It has not been run on a microcontroller or a drone, so there is no timing here.
- Keep a fixed rule after the model, and stop when a reading is missing. Without the check in `drone_decide.h`, a missing
  number can come out as `continue`.
