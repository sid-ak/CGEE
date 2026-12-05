# Analysis

Version-controlled scripts that compute every reported metric from the raw records in `data/`, and the derived files and figures they produce. A derived file is never edited by hand: a change to a result comes from changing its script and running it again. Scripts are built and tested on pilot data, then run on the final data.

`pilot/results.md` holds the reproduction pilot's measures and outcome, and `pilot_varied/results.md` those of its varied-load follow-up, with every load pooled. `cgee.pilot_analysis` writes both.
