# Analysis

Version-controlled scripts that compute every reported metric from the raw records in `data/`, and the derived files and figures they produce. A derived file is never edited by hand: a change to a result comes from changing its script and running it again. Scripts are built and tested on pilot data, then run on the final data.

`cgee.pilot_analysis` writes the pilot results. Each file ends with the environment its records were produced in.

- `pilot/results.md`: the reproduction pilot's measures and outcome.
- `pilot_varied/results.md`: its varied-load follow-up, with every load pooled.
- `pilot_high/results.md`: the high-load run of one edge, with every load pooled and the server's state at each fork.
- `pilot_constant/results.md`: the constant-load run of the same edge, laid out as the high-load results.
- `pilot_reasoning/results.md`: reasoning answers of review-approve and build-warnings under the high and constant loads, with where each minority answer was locked in and the margin there.
- `pilot_verdict_first/results.md`: build-warnings answered verdict first under the constant load, laid out as the reasoning-under-load results.
