"""Pydantic models for the data formats the system exchanges.

- DecisionRecord: one line of the append-only JSON Lines trace, written for every routing decision.
  Every policy writes the same shape, so the analysis reads all runs the same way.
- GateConfig: the settings file that calibration produces and the runtime gate reads.
- RunLogEntry: one line of the append-only run log, which records every run that was attempted
  (RunStarted) and how it ended (RunFinished), including runs that failed and wrote no records.
- PilotRecord: one replay of the reproduction pilot, which varies server load and answer format and
  so records fields the decision record does not have.

The JSON Schema files in schemas/ are exported from these models by cgee.export_schemas. JSON Schema
checks the shape of a record (field names, types and ranges). The rules that tie several fields
together, such as "a resampled decision must carry its vote counts", are checked only here, in the
model validators.
"""

from datetime import date
from enum import Enum
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, RootModel, model_validator

# A SHA-256 digest written as 64 lowercase hexadecimal characters.
SHA256_PATTERN = r"^[0-9a-f]{64}$"

# A full Git commit hash: 40 lowercase hexadecimal characters.
GIT_COMMIT_PATTERN = r"^[0-9a-f]{40}$"


class Policy(str, Enum):
    """The routing policy a run uses."""

    SINGLE_SHOT = "single_shot"
    CONFIDENCE_GATED = "confidence_gated"
    """Version 1: the proposal's band. Version 2: P5, the cutoff on verdict log-odds of ADR 0008."""
    PREDICATE_HARDENED = "predicate_hardened"
    INSTABILITY_GATED = "instability_gated"
    """P2: resamples an edge whose calibration flip rate is above the threshold."""
    FRAGILITY_GATED = "fragility_gated"
    """P4: branches the first answer's near-ties; a branch reaching the other verdict escalates."""


class GateBranch(str, Enum):
    """The path a single routing decision took through its policy."""

    SINGLE_SHOT = "single_shot"
    """One model call, accepted as returned: single-shot, or a predicate-hardened edge with no rewrite."""

    ACCEPTED = "accepted"
    """Confidence-gated: the first call's probability was outside the band, so it was accepted as is."""

    SETTLED = "settled"
    """Confidence-gated: the probability was inside the band, and the resampled vote settled."""

    BRANCHED = "branched"
    """Fragility-gated: every branch reached the first answer's verdict, so it was accepted."""

    ESCALATED_PREDICATE = "escalated_predicate"
    """Confidence-gated: the vote did not settle, and the edge's typed predicate made the decision."""

    ESCALATED_HUMAN = "escalated_human"
    """Confidence-gated: the vote did not settle and there is no typed predicate, so a person decides."""

    PREDICATE = "predicate"
    """Predicate-hardened: the edge's typed predicate made the decision, with no model call."""


# Branches that start with one model call, and branches that resampled after it.
BRANCHES_WITH_FIRST_CALL = {
    GateBranch.SINGLE_SHOT,
    GateBranch.ACCEPTED,
    GateBranch.SETTLED,
    GateBranch.BRANCHED,
    GateBranch.ESCALATED_PREDICATE,
    GateBranch.ESCALATED_HUMAN,
}
BRANCHES_WITH_VOTES = {GateBranch.SETTLED, GateBranch.ESCALATED_PREDICATE, GateBranch.ESCALATED_HUMAN}
ESCALATED_BRANCHES = {GateBranch.ESCALATED_PREDICATE, GateBranch.ESCALATED_HUMAN}

# The branches each policy may produce. The policies that vote share theirs.
VOTING_BRANCHES = {
    GateBranch.ACCEPTED,
    GateBranch.SETTLED,
    GateBranch.ESCALATED_PREDICATE,
    GateBranch.ESCALATED_HUMAN,
}
BRANCHES_BY_POLICY = {
    Policy.SINGLE_SHOT: {GateBranch.SINGLE_SHOT},
    Policy.CONFIDENCE_GATED: VOTING_BRANCHES,
    Policy.INSTABILITY_GATED: VOTING_BRANCHES,
    Policy.FRAGILITY_GATED: {
        GateBranch.ACCEPTED,
        GateBranch.BRANCHED,
        GateBranch.ESCALATED_PREDICATE,
        GateBranch.ESCALATED_HUMAN,
    },
    Policy.PREDICATE_HARDENED: {GateBranch.PREDICATE, GateBranch.SINGLE_SHOT},
}
GATED_POLICIES = {Policy.CONFIDENCE_GATED, Policy.INSTABILITY_GATED, Policy.FRAGILITY_GATED}


def raise_if_problems(problems: list[str]) -> None:
    """Raise one ValueError listing every broken rule, so a bad record reports all of them at once."""
    if problems:
        raise ValueError("; ".join(problems))


class StrictModel(BaseModel):
    """Base for every schema model: unknown fields are an error, so a typo cannot pass silently."""

    model_config = ConfigDict(extra="forbid")


class Votes(StrictModel):
    """How the k resampled evaluations of one decision split between the two outcomes."""

    holds: int = Field(ge=0, description="Resampled evaluations that judged the condition to hold.")
    fails: int = Field(ge=0, description="Resampled evaluations that judged the condition not to hold.")
    no_verdict: int = Field(default=0, ge=0, description="Resampled evaluations that gave no verdict.")


class ServingSetup(StrictModel):
    """The model and serving setup a decision ran under, or a gate configuration was fitted on."""

    model: str = Field(description="Model repository, for example Qwen/Qwen3.5-9B.")
    model_revision: str = Field(description="Exact model revision (commit hash) that was served.")
    serving_manifest: str = Field(description="Path of the serving environment manifest in configs/.")
    batch_size: int = Field(ge=1, description="Batch size the server ran with.")


class RunMetadata(ServingSetup):
    """What a decision was made under, so that every decision is attributable."""

    seed: int = Field(description="Sampling seed sent with the model calls.")
    temperature: float = Field(ge=0, description="Sampling temperature sent with the model calls.")
    gate_config_id: str | None = Field(
        default=None,
        description="config_id of the gate configuration in force. Required for the confidence-gated policy.",
    )


class RunStatus(str, Enum):
    """How a run ended."""

    COMPLETED = "completed"
    """Every replay succeeded and the records file was written."""

    FAILED = "failed"
    """The run stopped with an error. Its records were not written; the error says why."""


class RunLogFields(StrictModel):
    """Fields shared by both kinds of run log entry."""

    schema_version: Literal[1] = 1
    run_id: str = Field(description="The run's identifier, the same as in its decision records.")
    recorded_at: AwareDatetime = Field(description="When this entry was written, with a time zone.")
    backfilled: bool = Field(
        default=False,
        description="True for an entry written after the fact, for a run that predates the run log.",
    )
    note: str | None = Field(
        default=None,
        description="Free text. Required for a backfilled entry: where its values came from.",
    )

    def backfill_problems(self) -> list[str]:
        """Return the broken rule, if any, for a backfilled entry: it must say where its values came from."""
        if self.backfilled and not self.note:
            return ["a backfilled entry must give a note saying where its values came from"]
        return []


class RunStarted(RunLogFields):
    """Written before a run's first model call, so that every attempt is recorded, even one that crashes."""

    event: Literal["started"] = "started"
    tool: str = Field(description="The module that ran, for example cgee.replay.")
    policy: Policy
    edge_id: str = Field(description="Identifier of the edge in the corpus.")
    edge_file: str = Field(description="Path of the edge file, relative to the repository root.")
    snapshot_hash: str = Field(
        pattern=SHA256_PATTERN, description="SHA-256 of the edge's frozen upstream state snapshot."
    )
    replays_requested: int = Field(ge=1, description="How many replays the run was asked for.")
    output_file: str = Field(description="Where the records go if the run completes.")
    serving_manifest: str = Field(description="Path of the serving environment manifest in configs/.")
    code_commit: str = Field(
        pattern=GIT_COMMIT_PATTERN, description="The Git commit checked out when the run started."
    )
    code_modified: bool = Field(
        description="True when files outside data/ differed from code_commit, so the code that ran "
        "is not exactly the commit."
    )

    @model_validator(mode="after")
    def check_backfill(self) -> "RunStarted":
        """Check that a backfilled entry says where its values came from."""
        raise_if_problems(self.backfill_problems())
        return self


class RunFinished(RunLogFields):
    """Written when a run ends, whether it completed or failed. A started run with none crashed."""

    event: Literal["finished"] = "finished"
    status: RunStatus
    replays_collected: int = Field(ge=0, description="Replays that had succeeded when the run ended.")
    output_file: str | None = Field(
        description="The records file. Empty for a failed run, which writes no records."
    )
    error: str | None = Field(description="The error that stopped a failed run. Empty for a completed run.")

    @model_validator(mode="after")
    def check_status(self) -> "RunFinished":
        """Check that a completed run names its file and no error, and a failed run the reverse."""
        problems = self.backfill_problems()
        if self.status == RunStatus.COMPLETED:
            if self.output_file is None:
                problems.append("a completed run must name its output_file")
            if self.error is not None:
                problems.append("a completed run has no error")
        else:
            if self.output_file is not None:
                problems.append("a failed run writes no records, so it has no output_file")
            if not self.error:
                problems.append("a failed run must give the error that stopped it")
        raise_if_problems(problems)
        return self


class RunLogEntry(RootModel[Annotated[RunStarted | RunFinished, Field(discriminator="event")]]):
    """One line of the run log: a run starting, or a run finishing. The event field says which."""


class Load(str, Enum):
    """How busy the server was while a pilot replay ran."""

    SEQUENTIAL = "sequential"
    """One request at a time: the replay's request was the only one on the server."""

    MIXED = "mixed"
    """The replay's request ran while background requests of varying length were kept in flight."""

    VARIED = "varied"
    """Background traffic with random gaps ran for the whole cell, and replays were sent at random moments."""

    HIGH = "high"
    """Like varied, but 10 of the 15 background workers sent without pause, keeping 10 to 15 running."""

    CONSTANT = "constant"
    """Like high, but all 15 background workers sent without pause, keeping 15 on the server.

    Fewer than 15 produce output while a new background request reads its prompt.
    """


# The loads whose replays are streamed and recorded with a timeline of the background requests.
TIMELINE_LOADS = (Load.HIGH, Load.CONSTANT)


class AnswerFormat(str, Enum):
    """How a pilot replay asked the model to answer."""

    ONE_WORD = "one_word"
    """The answer is one token, yes or no."""

    REASONING = "reasoning"
    """A short explanation, then a fixed final line giving the verdict."""

    VERDICT_FIRST = "verdict_first"
    """The verdict, yes or no, as the first word, then a short explanation."""


class BackgroundSpan(StrictModel):
    """One background request that was on the server during a replay's answer.

    Times are in milliseconds relative to the moment the replay's request was sent, on the client's
    clock, so a request sent before the replay has a negative `sent_ms`.
    """

    sent_ms: float = Field(description="When the background request was sent.")
    first_output_ms: float = Field(description="When its first output arrived.")
    finished_ms: float = Field(description="When it finished.")
    prompt_tokens: int = Field(ge=0, description="Its prompt tokens, as the server reported them.")
    completion_tokens: int = Field(ge=0, description="Its generated tokens, as the server reported them.")


class TokenAlternative(StrictModel):
    """One of the most likely tokens at one position of an answer, as the server reported it."""

    token: str = Field(description="The token's text.")
    logprob: float = Field(le=0, description="Its log-probability at that position.")


class AnswerCall(StrictModel):
    """One answer from the model to one request: the answer, its verdict, what it cost and the load it met.

    The pilot records and the study's model calls share these fields and their checks.
    """

    max_tokens: int = Field(ge=1, description="Output-token limit sent with the request.")

    # The answer.
    answer_text: str = Field(description="The model's whole answer.")
    answer_tokens: list[str] = Field(description="The answer's tokens, in order.")
    finish_reason: str = Field(description="Why generation stopped, as the server reported it.")
    verdict: bool | None = Field(
        description="True when the verdict is yes, false when no. Empty when no verdict was found."
    )
    verdict_position: int | None = Field(
        default=None, ge=0, description="Index in answer_tokens of the verdict token."
    )
    yes_probability: float | None = Field(
        default=None, ge=0, le=1, description="Probability the model gave to yes at the verdict position."
    )
    no_probability: float | None = Field(
        default=None,
        ge=0,
        le=1,
        description="Probability the model gave to no at the verdict position, summed over its spellings. "
        "Empty when there is no verdict, and in records written before it was kept.",
    )

    # Load and cost.
    background_requests: int = Field(
        ge=0,
        description="Background requests in flight when the request was sent: "
        "their output had started and had not finished.",
    )
    prompt_tokens: int = Field(ge=0, description="Prompt tokens of the request.")
    completion_tokens: int = Field(ge=0, description="Generated tokens of the request.")
    latency_ms: float = Field(ge=0, description="Wall-clock time of the request, in milliseconds.")

    # Timeline, recorded under the high and constant loads.
    token_times_ms: list[float] | None = Field(
        default=None,
        description="Arrival time of each answer token, in milliseconds after the request was sent. "
        "Filled in when the answer was streamed.",
    )
    background_timeline: list[BackgroundSpan] | None = Field(
        default=None,
        description="Every background request that was on the server at some point during the answer.",
    )
    token_alternatives: list[list[TokenAlternative]] | None = Field(
        default=None,
        description="The most likely tokens at each answer token, most likely first. "
        "Filled in when the run kept them.",
    )

    @model_validator(mode="after")
    def check_answer_agrees(self) -> "AnswerCall":
        """Check that a verdict comes with its position and probability, and that lists match the tokens."""
        problems = []
        verdict_fields = [self.verdict, self.verdict_position, self.yes_probability]
        filled = 0
        for value in verdict_fields:
            if value is not None:
                filled += 1
        if filled not in (0, len(verdict_fields)):
            problems.append("verdict, verdict_position and yes_probability are all filled in or all empty")
        if self.verdict is None and self.no_probability is not None:
            problems.append("an answer with no verdict has no no_probability")
        if self.verdict_position is not None and self.verdict_position >= len(self.answer_tokens):
            problems.append("verdict_position must point at one of the answer_tokens")
        if self.token_times_ms is not None and len(self.token_times_ms) != len(self.answer_tokens):
            problems.append("token_times_ms has one time for each of the answer_tokens")
        if self.token_alternatives is not None and len(self.token_alternatives) != len(self.answer_tokens):
            problems.append("token_alternatives has one list for each of the answer_tokens")
        raise_if_problems(problems)
        return self

    def deciding_probability(self) -> float | None:
        """Return the probability of the verdict the answer gave: of yes for a yes, of no for a no.

        Each is summed over its spellings at the verdict position. Records written before the probability
        of no was kept have only the probability of yes; for a no verdict they give 1 minus it, the
        probability of every token other than yes, which is what those records stored.
        Empty when the answer has no verdict.
        """
        if self.yes_probability is None:
            return None
        if self.verdict is False:
            if self.no_probability is not None:
                return self.no_probability
            return 1 - self.yes_probability
        return self.yes_probability


def margin_problems(resample_count: int, settlement_margin: int) -> list[str]:
    """Return the problem with a settlement margin no vote of k answers could reach, or nothing."""
    if settlement_margin > resample_count:
        return ["settlement_margin cannot exceed resample_count, or no vote could ever settle"]
    return []


def load_problems(load: Load, answer: AnswerCall) -> list[str]:
    """Return every way an answer's load fields contradict the load it was asked under."""
    problems = []
    if load == Load.SEQUENTIAL and answer.background_requests != 0:
        problems.append("a sequential replay has no background requests")
    if load == Load.MIXED and answer.background_requests == 0:
        problems.append("a mixed-load replay must have had background requests in flight")
    if load in TIMELINE_LOADS and answer.background_timeline is None:
        problems.append(f"a {load.value}-load replay has a background timeline")
    if load not in TIMELINE_LOADS and (
        answer.background_timeline is not None or answer.token_times_ms is not None
    ):
        problems.append("only a high-load or constant-load replay has a timeline")
    return problems


class PilotRecord(AnswerCall):
    """One replay of the reproduction pilot: one line of a pilot records file."""

    schema_version: Literal[1] = 1

    # Which replay this is.
    run_id: str = Field(description="Identifier shared by every record of one run, which is one cell.")
    edge_id: str = Field(description="Identifier of the pilot edge.")
    replay_index: int = Field(ge=0, description="Position of this replay within its cell, from 0.")
    recorded_at: AwareDatetime = Field(description="When the replay finished, with a time zone.")
    load: Load
    answer_format: AnswerFormat

    # What was asked.
    condition: str = Field(description="The edge condition as evaluated, in natural language.")
    snapshot_hash: str = Field(
        pattern=SHA256_PATTERN, description="SHA-256 of the frozen upstream state snapshot."
    )

    run: RunMetadata

    @model_validator(mode="after")
    def check_load_agrees(self) -> "PilotRecord":
        """Check that the load fields fit the load the replay was asked under."""
        raise_if_problems(load_problems(self.load, self))
        return self


def count_votes(resamples: list) -> "Votes":
    """Return the vote of resampled answers: how many said yes, how many no, and how many gave no verdict."""
    holds = 0
    fails = 0
    no_verdict = 0
    for call in resamples:
        if call.verdict is True:
            holds += 1
        elif call.verdict is False:
            fails += 1
        else:
            no_verdict += 1
    return Votes(holds=holds, fails=fails, no_verdict=no_verdict)


class CallRole(str, Enum):
    """Why a model call was made within one routing decision."""

    FIRST = "first"
    """The decision's first answer."""

    RESAMPLE = "resample"
    """One of the k answers a voting gate asks for after the first."""

    BRANCH = "branch"
    """A completion of the first answer from the other token at one near-tie."""


class ModelCall(AnswerCall):
    """One model call within a routing decision, as the study records it."""

    role: CallRole


class DecisionRecord(StrictModel):
    """One routing decision: one line of the append-only JSON Lines trace.

    Version 1 is the proposal's record. Version 2 is the study's: it adds the load and answer format
    the decision was asked under, and every model call with its full answer, its timeline and the
    most likely tokens at each answer token. A version 2 record from a first answer with no verdict
    has no decision; the analysis counts that as a route of its own.
    """

    schema_version: Literal[1, 2] = 1

    # Which decision this is.
    run_id: str = Field(description="Identifier shared by every record of one run.")
    policy: Policy
    edge_id: str = Field(description="Identifier of the edge in the corpus.")
    replay_index: int = Field(ge=0, description="Position of this replay within its edge's series, from 0.")
    recorded_at: AwareDatetime = Field(description="When the decision finished, with a time zone.")

    # Which pass through a pipeline the decision was made in. Empty for a decision made on its own.
    pipeline_run_id: str | None = Field(
        default=None,
        description="Identifier shared by every decision of one pass through a pipeline.",
    )
    pipeline_step: int | None = Field(
        default=None,
        ge=0,
        description="Position of this decision within its pass through the pipeline, from 0.",
    )

    # What was decided on.
    condition: str = Field(description="The edge condition as evaluated, in natural language.")
    snapshot_hash: str = Field(
        pattern=SHA256_PATTERN, description="SHA-256 of the frozen upstream state snapshot."
    )

    # The first model call. Empty when a typed predicate decided without a model call.
    first_decision: bool | None = Field(
        default=None, description="The first call's judgment: true when the condition holds."
    )
    first_probability: float | None = Field(
        default=None, ge=0, le=1, description="Probability of the deciding token in the first call."
    )

    # The gate: accept, resample or escalate.
    gate_branch: GateBranch
    votes: Votes | None = Field(default=None, description="The resampled vote, when there was one.")
    escalation_reason: str | None = Field(default=None, description="Why the decision was escalated.")

    # The outcome. Empty only when the decision went to a person.
    decision: bool | None = Field(description="The routing decision: true when the condition holds.")

    # Cost of the decision.
    inference_calls: int = Field(ge=0, description="Model calls made for this decision.")
    prompt_tokens: int = Field(ge=0, description="Prompt tokens across all of this decision's calls.")
    completion_tokens: int = Field(ge=0, description="Generated tokens across all of this decision's calls.")
    latency_ms: float = Field(ge=0, description="Wall-clock time for the whole decision, in milliseconds.")

    # Version 2: what the decision was asked under, and every model call it made.
    load: Load | None = Field(default=None, description="The load the decision was asked under. Version 2.")
    answer_format: AnswerFormat | None = Field(
        default=None, description="The answer format asked for. Version 2."
    )
    calls: list[ModelCall] | None = Field(default=None, description="Every model call, in order. Version 2.")

    run: RunMetadata

    @model_validator(mode="after")
    def check_fields_agree(self) -> "DecisionRecord":
        """Check the rules that tie fields together; collect every broken rule into one error."""
        problems = []
        branch = self.gate_branch
        if self.schema_version == 2:
            problems.extend(self.version_2_problems())
        elif self.load is not None or self.answer_format is not None or self.calls is not None:
            problems.append("load, answer_format and calls belong to version 2 records only")
        # A version 2 first answer with no verdict leaves the decision empty.
        no_verdict = self.schema_version == 2 and bool(self.calls) and self.calls[0].verdict is None
        # Version 2 checks a no-verdict first answer's empty fields itself, with its own message.

        if branch not in BRANCHES_BY_POLICY[self.policy]:
            problems.append(f"policy {self.policy.value} cannot produce gate branch {branch.value}")

        if (self.pipeline_run_id is None) != (self.pipeline_step is None):
            problems.append("pipeline_run_id and pipeline_step are given together or not at all")

        if self.policy in GATED_POLICIES and self.run.gate_config_id is None:
            problems.append(
                f"a {self.policy.value} record must name its gate configuration in gate_config_id"
            )

        if branch in BRANCHES_WITH_FIRST_CALL:
            # A version 2 first answer with no verdict leaves both empty; version_2_problems checks that.
            if not no_verdict and (self.first_decision is None or self.first_probability is None):
                problems.append(f"branch {branch.value} must record first_decision and first_probability")
        else:
            if self.first_decision is not None or self.first_probability is not None:
                problems.append(f"branch {branch.value} makes no model call, so it has no first call")

        if self.policy == Policy.FRAGILITY_GATED:
            if self.votes is not None:
                problems.append("a fragility-gated decision branches rather than votes, so it has no votes")
        elif branch in BRANCHES_WITH_VOTES:
            if self.votes is None:
                problems.append(f"branch {branch.value} resampled, so it must record votes")
        else:
            if self.votes is not None:
                problems.append(f"branch {branch.value} did not resample, so it has no votes")

        if branch in ESCALATED_BRANCHES:
            if not self.escalation_reason:
                problems.append(f"branch {branch.value} must give an escalation_reason")
        else:
            if self.escalation_reason is not None:
                problems.append(f"branch {branch.value} was not escalated, so it has no escalation_reason")

        if branch == GateBranch.ESCALATED_HUMAN:
            if self.decision is not None:
                problems.append("a decision escalated to a person has no routing decision in the record")
        elif not no_verdict:
            if self.decision is None:
                problems.append(f"branch {branch.value} must record its routing decision")

        expected_calls = self.expected_inference_calls()
        if expected_calls is not None and self.inference_calls != expected_calls:
            problems.append(
                f"branch {branch.value} implies {expected_calls} model calls, not {self.inference_calls}"
            )

        if branch in (GateBranch.SINGLE_SHOT, GateBranch.ACCEPTED, GateBranch.BRANCHED):
            if self.decision != self.first_decision:
                problems.append(f"branch {branch.value} accepts the first call, so decision must equal it")

        if branch == GateBranch.SETTLED and self.votes is not None:
            if self.votes.holds == self.votes.fails:
                problems.append("a tied vote cannot settle a decision")
            else:
                majority_holds = self.votes.holds > self.votes.fails
                if self.decision != majority_holds:
                    problems.append("a settled decision must match the majority of the vote")

        raise_if_problems(problems)
        return self

    def version_2_problems(self) -> list[str]:
        """Return every way a version 2 record's calls disagree with its summary fields or its load."""
        problems = []
        if self.load is None or self.answer_format is None or self.calls is None:
            return ["a version 2 record has load, answer_format and calls"]
        if len(self.calls) != self.inference_calls:
            problems.append("inference_calls counts the calls")
        prompt_tokens = 0
        completion_tokens = 0
        for call in self.calls:
            prompt_tokens += call.prompt_tokens
            completion_tokens += call.completion_tokens
            # A branch runs where the gate configuration puts it, not under the decision's load.
            if call.role != CallRole.BRANCH:
                problems.extend(load_problems(self.load, call))
        if prompt_tokens != self.prompt_tokens or completion_tokens != self.completion_tokens:
            problems.append("prompt_tokens and completion_tokens are the sums over the calls")
        if self.calls and self.calls[0].role != CallRole.FIRST:
            problems.append("the first call has the role first")
        later_roles = set()
        for call in self.calls[1:]:
            later_roles.add(call.role)
        if CallRole.FIRST in later_roles:
            problems.append("only the first call has the role first")
        if CallRole.BRANCH in later_roles and self.policy != Policy.FRAGILITY_GATED:
            problems.append("only a fragility-gated decision has branch calls")
        if CallRole.RESAMPLE in later_roles and self.policy == Policy.FRAGILITY_GATED:
            problems.append("a fragility-gated decision has no resampled calls")
        if self.votes is not None:
            resamples = []
            for call in self.calls[1:]:
                if call.role == CallRole.RESAMPLE:
                    resamples.append(call)
            if count_votes(resamples) != self.votes:
                problems.append("votes count the resampled calls' verdicts")
        if self.calls:
            first = self.calls[0]
            if self.first_decision != first.verdict:
                problems.append("first_decision is the first call's verdict")
            deciding = first.deciding_probability()
            if deciding is None:
                if self.first_decision is not None or self.first_probability is not None:
                    problems.append(
                        "a first answer with no verdict has no first_decision or first_probability"
                    )
            elif self.first_probability is None or abs(self.first_probability - deciding) > 1e-9:
                problems.append("first_probability is the probability of the first call's verdict token")
        return problems

    def expected_inference_calls(self) -> int | None:
        """Return how many model calls the branch implies, or None when the votes needed are missing."""
        if self.gate_branch == GateBranch.PREDICATE:
            return 0
        if self.gate_branch in (GateBranch.SINGLE_SHOT, GateBranch.ACCEPTED):
            return 1
        if self.votes is None:
            # A fragility-gated decision's branches are counted from its calls in version 2.
            return None
        # The first call plus every resampled evaluation.
        return 1 + self.votes.holds + self.votes.fails + self.votes.no_verdict


class InstabilitySettings(StrictModel):
    """The instability-gated policy's (P2) fitted settings, with the calibration flip rates it reads."""

    threshold: float = Field(
        ge=0, le=1, description="An edge whose calibration flip rate is above this is gated."
    )
    resample_count: int = Field(ge=1, description="k: answers asked for a gated edge's vote.")
    settlement_margin: int = Field(
        ge=1, description="Votes by which the majority must lead for the vote to settle."
    )
    edge_flip_rates: dict[str, float] = Field(description="Each corpus edge's calibration flip rate.")
    gated_edges: list[str] = Field(description="The corpus edges whose flip rate is above the threshold.")

    @model_validator(mode="after")
    def check_settings_agree(self) -> "InstabilitySettings":
        """Check that the margin can be reached and the gated edges are exactly those above the threshold."""
        problems = []
        problems.extend(margin_problems(self.resample_count, self.settlement_margin))
        above = []
        for edge_id, rate in self.edge_flip_rates.items():
            if rate > self.threshold:
                above.append(edge_id)
        if sorted(above) != sorted(self.gated_edges):
            problems.append("gated_edges are the edges whose flip rate is above the threshold")
        raise_if_problems(problems)
        return self


class FragilitySettings(StrictModel):
    """The fragility-gated policy's (P4) settings, found on the pilot edges."""

    near_tie_gap: float = Field(
        ge=0, description="Widest log-probability gap at which a position is branched."
    )
    branch_limit: int = Field(
        ge=0, description="Most branches per decision, closest first; 0 for every near-tie."
    )
    branch_load: Load = Field(description="Where branches run: sequential on the pinned server, or constant.")


class ConfidenceSettings(StrictModel):
    """P5's setting, fixed by ADR 0008: the cutoff on a first answer's verdict log-odds."""

    log_odds_threshold: float = Field(
        description="A first answer with verdict log-odds below this is resampled, with P2's k and margin."
    )


class GateConfig(StrictModel):
    """Gate settings fitted by calibration and read by the runtime gate.

    Version 1 is the proposal's confidence band. Version 2 holds the study's two gated policies:
    the instability-gated policy's settings, and the fragility-gated policy's, or the reason it was
    dropped. Version 3 adds the confidence-gated policy's cutoff.
    """

    schema_version: Literal[1, 2, 3] = 1
    config_id: str = Field(description="Identifier that decision records cite in run.gate_config_id.")
    fitted_on: date = Field(description="Date the thresholds were fitted.")
    fitted_for: ServingSetup = Field(
        description="The setup the thresholds were fitted on; valid only for it."
    )

    # Version 1: the proposal's confidence band.
    band_lower: float | None = Field(
        default=None, ge=0, le=1, description="Lower band boundary on the deciding probability. Version 1."
    )
    band_upper: float | None = Field(
        default=None, ge=0, le=1, description="Upper band boundary on the deciding probability. Version 1."
    )
    resample_count: int | None = Field(
        default=None, ge=1, description="k: resampled evaluations for an in-band decision. Version 1."
    )
    settlement_margin: int | None = Field(
        default=None,
        ge=1,
        description="Votes by which the majority must lead for the decision to settle. Version 1.",
    )

    # Version 2: the study's gated policies.
    instability: InstabilitySettings | None = Field(default=None, description="P2's settings. Version 2.")
    fragility: FragilitySettings | None = Field(
        default=None, description="P4's settings, unless dropped. Version 2."
    )
    confidence: ConfidenceSettings | None = Field(default=None, description="P5's setting. Version 3.")
    fragility_dropped: str | None = Field(
        default=None, description="Why P4 was dropped, if it was. Version 2."
    )

    @model_validator(mode="after")
    def check_band_and_margin(self) -> "GateConfig":
        """Check each version's fields: a band with a reachable margin, or both gated policies covered."""
        problems = []
        band_fields = [self.band_lower, self.band_upper, self.resample_count, self.settlement_margin]
        if self.schema_version == 1:
            for value in band_fields:
                if value is None:
                    problems.append(
                        "a version 1 configuration has its band, resample_count and settlement_margin"
                    )
                    break
            if (
                self.instability is not None
                or self.fragility is not None
                or self.fragility_dropped is not None
                or self.confidence is not None
            ):
                problems.append(
                    "instability, fragility, fragility_dropped and confidence belong to version 2 and later"
                )
            if not problems:
                if self.band_lower >= self.band_upper:
                    problems.append("band_lower must be below band_upper")
                problems.extend(margin_problems(self.resample_count, self.settlement_margin))
        else:
            for value in band_fields:
                if value is not None:
                    problems.append("the band, resample_count and settlement_margin belong to version 1 only")
                    break
            if self.instability is None:
                problems.append("a version 2 configuration has the instability-gated settings")
            if (self.fragility is None) == (self.fragility_dropped is None):
                problems.append(
                    "a version 2 configuration has either fragility settings or the reason P4 was dropped"
                )
            if self.schema_version == 2 and self.confidence is not None:
                problems.append("confidence belongs to version 3 only")
            if self.schema_version == 3 and self.confidence is None:
                problems.append("a version 3 configuration has the confidence-gated setting")
        raise_if_problems(problems)
        return self


class BranchRecord(AnswerCall):
    """One branch of the fragility gate: a first answer continued from the other token at one near-tie.

    The answer fields hold the whole branched answer: the first answer's tokens before the near-tie,
    the other token, and the server's continuation. Its verdict is read from that whole answer.
    """

    schema_version: Literal[1] = 1

    run_id: str = Field(description="Identifier shared by every branch of one check, which is one edge.")
    edge_id: str = Field(description="Identifier of the edge.")
    recorded_at: AwareDatetime = Field(description="When the branch finished, with a time zone.")
    snapshot_hash: str = Field(pattern=SHA256_PATTERN, description="SHA-256 of the frozen snapshot.")
    source_run_id: str = Field(description="Run of the decision record whose first answer was branched.")
    source_replay_index: int = Field(ge=0, description="Replay index of that decision record.")
    source_load: Load = Field(description="The load that first answer was asked under.")
    first_verdict: bool | None = Field(description="The first answer's verdict.")
    position: int = Field(ge=0, description="Index in the first answer's tokens of the near-tie.")
    chosen_token: str = Field(description="The token the first answer took there.")
    rival_token: str = Field(description="The most likely other token there, which the branch takes.")
    gap: float = Field(description="Log-probability of the chosen token minus that of the rival.")
    continuation_tokens: int = Field(ge=0, description="Tokens the server generated after the rival token.")
    load: Load

    run: RunMetadata

    @model_validator(mode="after")
    def check_branch_agrees(self) -> "BranchRecord":
        """Check that the branch starts with the rival token at the near-tie and fits its load."""
        problems = []
        if self.position >= len(self.answer_tokens) or self.answer_tokens[self.position] != self.rival_token:
            problems.append("the branched answer takes the rival token at the near-tie")
        if self.chosen_token == self.rival_token:
            problems.append("the rival token differs from the chosen token")
        problems.extend(load_problems(self.load, self))
        raise_if_problems(problems)
        return self


class EdgeRole(str, Enum):
    """The part an edge file plays in the study."""

    CORPUS = "corpus"
    """A real judgment condition from the harvest, with a snapshot in which it is in question."""

    NEGATIVE_CONTROL = "negative control"
    """A real predicate-like condition from the harvest, with a snapshot that settles it."""

    BOUNDARY = "boundary"
    """A corpus condition with a snapshot edited one step along its evidence, toward yes or no."""


class AuthorAnswer(str, Enum):
    """The answer the snapshot's author wrote it for."""

    YES = "yes"
    NO = "no"
    IN_QUESTION = "in question"


# Snapshots are at most this long, so an edge, its question and a reasoning answer fit the serving limits.
SNAPSHOT_MAX_CHARACTERS = 3000


class CorpusEdge(StrictModel):
    """One frozen edge of the study: a harvested condition, the question asked, and its snapshot."""

    edge_id: str = Field(
        pattern=r"^(corpus|control|boundary)-[a-z0-9]+(-[a-z0-9]+)*$", description="Identifier of the edge."
    )
    role: EdgeRole
    source: str = Field(min_length=1, description="The routing point the condition comes from, as harvested.")
    source_url: str = Field(min_length=1, description="Link to the deciding node in its pinned source.")
    decisive_text: str = Field(min_length=1, description="The source's decisive text, word for word.")
    yes_route: str = Field(min_length=1, description="The edge condition or label a yes answer takes.")
    condition: str = Field(
        min_length=1, description="The condition asked: the decisive text in declarative form."
    )
    snapshot: str = Field(
        min_length=1, max_length=SNAPSHOT_MAX_CHARACTERS, description="The frozen pipeline state, as text."
    )
    author_answer: AuthorAnswer
    author_note: str = Field(
        min_length=1, description="The evidence in the snapshot behind the author's answer."
    )

    @model_validator(mode="after")
    def check_role_agrees(self) -> "CorpusEdge":
        """Check that the identifier and the author's answer fit the edge's role."""
        problems = []
        if self.role == EdgeRole.CORPUS:
            if not self.edge_id.startswith("corpus-"):
                problems.append("a corpus edge's identifier starts with corpus-")
            if self.author_answer != AuthorAnswer.IN_QUESTION:
                problems.append("a corpus edge's snapshot leaves its condition in question")
        if self.role == EdgeRole.BOUNDARY and not self.edge_id.startswith("boundary-"):
            problems.append("a boundary edge's identifier starts with boundary-")
        if self.role == EdgeRole.NEGATIVE_CONTROL:
            if not self.edge_id.startswith("control-"):
                problems.append("a negative control's identifier starts with control-")
            if self.author_answer == AuthorAnswer.IN_QUESTION:
                problems.append("a negative control's snapshot settles its condition")
        raise_if_problems(problems)
        return self
