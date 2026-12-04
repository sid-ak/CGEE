"""Pydantic models for the two data formats the system exchanges (T03, #10).

- DecisionRecord: one line of the append-only JSON Lines trace, written for every routing decision
  (requirement FR5). Every policy writes the same shape, so the analysis reads all runs the same way.
- GateConfig: the settings file that calibration produces (FR9) and the runtime gate reads (FR2-FR4).

The JSON Schema files in schemas/ are exported from these models by cgee.export_schemas. JSON Schema
checks the shape of a record (field names, types and ranges). The rules that tie several fields
together, such as "a resampled decision must carry its vote counts", are checked only here, in the
model validators.
"""

from datetime import date, datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# A SHA-256 digest written as 64 lowercase hexadecimal characters.
SHA256_PATTERN = r"^[0-9a-f]{64}$"


class Policy(str, Enum):
    """The routing policy a run uses (evaluation design, ER1)."""

    SINGLE_SHOT = "P1"
    CONFIDENCE_GATED = "P2"
    PREDICATE_HARDENED = "P3"


class GateBranch(str, Enum):
    """The path a single routing decision took through its policy."""

    SINGLE_SHOT = "single_shot"
    """One model call, accepted as returned: P1, or a P3 edge with no typed-predicate rewrite."""

    ACCEPTED = "accepted"
    """P2: the first call's probability was outside the band, so it was accepted without resampling."""

    SETTLED = "settled"
    """P2: the probability was inside the band, and the resampled vote reached the settlement margin."""

    ESCALATED_PREDICATE = "escalated_predicate"
    """P2: the vote did not settle, and the edge's typed predicate made the decision."""

    ESCALATED_HUMAN = "escalated_human"
    """P2: the vote did not settle and the edge has no typed predicate, so the decision went to a person."""

    PREDICATE = "predicate"
    """P3: the edge's typed predicate made the decision, with no model call."""


# Branches that start with one model call, and branches that resampled after it.
BRANCHES_WITH_FIRST_CALL = {
    GateBranch.SINGLE_SHOT,
    GateBranch.ACCEPTED,
    GateBranch.SETTLED,
    GateBranch.ESCALATED_PREDICATE,
    GateBranch.ESCALATED_HUMAN,
}
BRANCHES_WITH_VOTES = {GateBranch.SETTLED, GateBranch.ESCALATED_PREDICATE, GateBranch.ESCALATED_HUMAN}
ESCALATED_BRANCHES = {GateBranch.ESCALATED_PREDICATE, GateBranch.ESCALATED_HUMAN}

# The branches each policy may produce.
BRANCHES_BY_POLICY = {
    Policy.SINGLE_SHOT: {GateBranch.SINGLE_SHOT},
    Policy.CONFIDENCE_GATED: {
        GateBranch.ACCEPTED,
        GateBranch.SETTLED,
        GateBranch.ESCALATED_PREDICATE,
        GateBranch.ESCALATED_HUMAN,
    },
    Policy.PREDICATE_HARDENED: {GateBranch.PREDICATE, GateBranch.SINGLE_SHOT},
}


class StrictModel(BaseModel):
    """Base for every schema model: unknown fields are an error, so a typo cannot pass silently."""

    model_config = ConfigDict(extra="forbid")


class Votes(StrictModel):
    """How the k resampled evaluations of one decision split between the two outcomes."""

    holds: int = Field(ge=0, description="Resampled evaluations that judged the condition to hold.")
    fails: int = Field(ge=0, description="Resampled evaluations that judged the condition not to hold.")


class RunMetadata(StrictModel):
    """What a decision was made under, so that every decision is attributable (QR4)."""

    model: str = Field(description="Model repository, for example Qwen/Qwen3.5-9B.")
    model_revision: str = Field(description="Exact model revision (commit hash) that was served.")
    serving_manifest: str = Field(description="Path of the serving environment manifest in configs/.")
    batch_size: int = Field(ge=1, description="Batch size the server ran with.")
    seed: int = Field(description="Sampling seed sent with the model calls.")
    temperature: float = Field(ge=0, description="Sampling temperature sent with the model calls.")
    gate_config_id: str | None = Field(
        default=None, description="config_id of the gate configuration in force. Required for P2."
    )


class DecisionRecord(StrictModel):
    """One routing decision: one line of the append-only JSON Lines trace (FR5, DR2)."""

    schema_version: Literal[1] = 1

    # Which decision this is.
    run_id: str = Field(description="Identifier shared by every record of one run.")
    policy: Policy
    edge_id: str = Field(description="Identifier of the edge in the corpus.")
    replay_index: int = Field(ge=0, description="Position of this replay within its edge's series, from 0.")
    recorded_at: datetime = Field(description="When the decision finished, with a time zone.")

    # What was decided on.
    condition: str = Field(description="The edge condition as evaluated, in natural language.")
    snapshot_hash: str = Field(
        pattern=SHA256_PATTERN, description="SHA-256 of the frozen upstream state snapshot."
    )

    # The first model call (FR1). Empty when a typed predicate decided without a model call.
    first_decision: bool | None = Field(
        default=None, description="The first call's judgment: true when the condition holds."
    )
    first_probability: float | None = Field(
        default=None, ge=0, le=1, description="Probability of the deciding token in the first call."
    )

    # The gate (FR2-FR4).
    gate_branch: GateBranch
    votes: Votes | None = Field(default=None, description="The resampled vote, when there was one (FR3).")
    escalation_reason: str | None = Field(default=None, description="Why the decision was escalated (FR4).")

    # The outcome. Empty only when the decision went to a person.
    decision: bool | None = Field(description="The routing decision: true when the condition holds.")

    # Cost of the decision.
    inference_calls: int = Field(ge=0, description="Model calls made for this decision.")
    prompt_tokens: int = Field(ge=0, description="Prompt tokens across all of this decision's calls.")
    completion_tokens: int = Field(ge=0, description="Generated tokens across all of this decision's calls.")
    latency_ms: float = Field(ge=0, description="Wall-clock time for the whole decision, in milliseconds.")

    run: RunMetadata

    @model_validator(mode="after")
    def check_fields_agree(self) -> "DecisionRecord":
        """Check the rules that tie fields together; collect every broken rule into one error."""
        problems = []
        branch = self.gate_branch

        if branch not in BRANCHES_BY_POLICY[self.policy]:
            problems.append(f"policy {self.policy.value} cannot produce gate branch {branch.value}")

        if self.policy == Policy.CONFIDENCE_GATED and self.run.gate_config_id is None:
            problems.append("a P2 record must name its gate configuration in run.gate_config_id")

        if branch in BRANCHES_WITH_FIRST_CALL:
            if self.first_decision is None or self.first_probability is None:
                problems.append(f"branch {branch.value} must record first_decision and first_probability")
        else:
            if self.first_decision is not None or self.first_probability is not None:
                problems.append(f"branch {branch.value} makes no model call, so it has no first call")

        if branch in BRANCHES_WITH_VOTES:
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
        else:
            if self.decision is None:
                problems.append(f"branch {branch.value} must record its routing decision")

        expected_calls = self.expected_inference_calls()
        if expected_calls is not None and self.inference_calls != expected_calls:
            problems.append(
                f"branch {branch.value} implies {expected_calls} model calls, not {self.inference_calls}"
            )

        if branch in (GateBranch.SINGLE_SHOT, GateBranch.ACCEPTED):
            if self.decision != self.first_decision:
                problems.append(f"branch {branch.value} accepts the first call, so decision must equal it")

        if branch == GateBranch.SETTLED and self.votes is not None:
            majority_holds = self.votes.holds > self.votes.fails
            if self.decision != majority_holds:
                problems.append("a settled decision must match the majority of the vote")

        if problems:
            raise ValueError("; ".join(problems))
        return self

    def expected_inference_calls(self) -> int | None:
        """Return how many model calls the branch implies, or None when the votes needed are missing."""
        if self.gate_branch == GateBranch.PREDICATE:
            return 0
        if self.gate_branch in (GateBranch.SINGLE_SHOT, GateBranch.ACCEPTED):
            return 1
        if self.votes is None:
            return None
        # The first call plus every resampled evaluation.
        return 1 + self.votes.holds + self.votes.fails


class FittedFor(StrictModel):
    """The model and serving setup a gate configuration was fitted on; it is valid only for these."""

    model: str = Field(description="Model repository, for example Qwen/Qwen3.5-9B.")
    model_revision: str = Field(description="Exact model revision (commit hash).")
    serving_manifest: str = Field(description="Path of the serving environment manifest in configs/.")
    batch_size: int = Field(ge=1, description="Batch size the calibration replays ran with.")


class GateConfig(StrictModel):
    """Gate settings fitted by calibration (FR9) and read by the runtime gate (FR2-FR4)."""

    schema_version: Literal[1] = 1
    config_id: str = Field(description="Identifier that decision records cite in run.gate_config_id.")
    fitted_on: date = Field(description="Date the thresholds were fitted.")
    fitted_for: FittedFor

    band_lower: float = Field(ge=0, le=1, description="Lower band boundary on the deciding probability.")
    band_upper: float = Field(ge=0, le=1, description="Upper band boundary on the deciding probability.")
    resample_count: int = Field(ge=1, description="k: resampled evaluations for an in-band decision (FR3).")
    settlement_margin: int = Field(
        ge=1, description="Votes by which the majority must lead for the decision to settle (FR4)."
    )

    @model_validator(mode="after")
    def check_band_and_margin(self) -> "GateConfig":
        """Check that the band is a real interval and that the margin can be reached with k votes."""
        problems = []
        if self.band_lower >= self.band_upper:
            problems.append("band_lower must be below band_upper")
        if self.settlement_margin > self.resample_count:
            problems.append("settlement_margin cannot exceed resample_count, or no vote could ever settle")
        if problems:
            raise ValueError("; ".join(problems))
        return self
