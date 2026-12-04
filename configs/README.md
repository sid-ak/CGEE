# Configurations

Settings that the experiment runs under, kept as versioned files so that every run can name the exact configuration it used:

- The serving environment manifest: machine, driver, inference engine, model and server settings.
- Gate configurations fitted by calibration: band boundaries, resample count and settlement margin.

A configuration that a run has used is not edited afterwards. A change produces a new file, and the gate configuration frozen after calibration does not change during the evaluation runs.
