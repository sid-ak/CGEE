# Milestones

One page per completed milestone of [the plan](https://github.com/sid-ak/CGEE/issues), written after that milestone was built: what it produced, how each piece works, and why each choice was made rather than the obvious alternative.

These pages are for a reader with no background in language-model serving and none in statistics. Every term is defined the first time it appears and then used normally, so the pages read start to finish without needing anything alongside them, but nothing is simplified away either. Where a decision was hard, the rejected alternative is named and the reason given. Where something was wrong the first time, that is written down too, because the correction usually explains the design.

They sit alongside the other documents rather than replacing any of them:

- The [overview](../../README.md) describes the study, the five routing policies it compares and the repository layout. It is the one to read first.
- [Decisions](../decisions/README.md) records single choices in isolation: what was picked, what was rejected, and why. Each is binding on the code.
- [Experiments](../experiments/README.md) holds each measurement's plan, fixed before its calls, and its results.
- The [GitHub issues](https://github.com/sid-ak/CGEE/issues) hold the plan: what each milestone and task is meant to deliver before it is built.
- These pages say what each milestone actually delivered once it was, and narrate the reasoning across a whole milestone rather than one decision at a time.

## Completed Milestones

- [Milestone 1: Pinned Serving Environment](Milestone-1-Explanation.md): a language model on hardware under the project's control, returning the probability behind every answer, and the code and record formats that ask it the same question many times and keep every answer.
- [Milestone 1.5: Reproduction Pilot](Milestone-1.5-Explanation.md): a pre-registered check of whether the model's routing decisions change from one run to the next under realistic conditions, and whether the confidence of the first answer predicts which decisions change.
- [Milestone 2: Frozen Edge Corpus](Milestone-2-Explanation.md): the real edge conditions the study tests, harvested from public Attractor-style pipelines and drawn by a fixed rule, each with a frozen state and controls, all hashed, with the decisions and protocol the later milestones follow.
- [Milestone 3: Calibration and Gate Configuration](Milestone-3-Explanation.md): every corpus edge and control asked on a busy and a pinned server, the noise floor, a prototype of the fragility gate fitted on the pilot edges, a test of whether one answer predicts instability, and the gate configuration fitted by rules committed in advance.
- [Milestone 4: Tested Runtime Gate](Milestone-4-Explanation.md): the confidence gate tested on edges nudged to the model's boundary and fixed as P5, the runtime gate for P1, P2, P4 and P5 with tests on recorded answers, the typed-rule rewrites for P3, a pipeline executor's dry run, and a pilot of every policy under load.
