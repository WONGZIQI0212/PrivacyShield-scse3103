"""Read-only, validated snapshot of P1's publication directory."""
import hashlib
import json
import re
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, model_validator

from .models import DTO, Nat, Score, Engine

ID = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")]
Hash = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Number = Annotated[float, Field(strict=True, ge=0)]
Numbers = dict[ID, Annotated[float, Field(strict=True)] | None]
Experiment = Literal["baseline_format_rules", "ml_hybrid", "ocr_easy_rapid", "preprocess_ablation",
                     "spatial_ablation", "tracking_ablation", "sampling_ablation",
                     "verification_cases", "robustness_slices"]


class Metric(DTO):
    tp: Nat
    fp: Nat
    fn: Nat
    precision_denominator: Nat
    recall_denominator: Nat
    precision: Score | None
    recall: Score | None
    f1: Score | None

    @model_validator(mode="after")
    def check(self):
        if (self.tp+self.fp != self.precision_denominator or self.tp+self.fn != self.recall_denominator
                or (self.precision is None) != (self.precision_denominator == 0)
                or (self.recall is None) != (self.recall_denominator == 0)
                or (self.f1 is None) != (self.tp == 0)):
            raise ValueError("Invalid denominators")
        return self


class Machine(DTO):
    cpu: str
    ram_gb: Number
    os: str
    gpu_used: Literal[False]


class Benchmark(DTO):
    engine: Engine
    accuracy: Score
    box_recall: Score
    latency_p50_ms: Number
    latency_p95_ms: Number
    peak_memory_mb: Number


class Bin(DTO):
    mean_confidence: Score
    observed_frequency: Score
    count: Nat


class Calibration(DTO):
    metric: ID
    value: Score | None
    bins: list[Bin]


class Selection(DTO):
    validation_dataset_version: ID
    selected_configuration: str
    candidate_results: Numbers


class Fold(DTO):
    fold_id: ID
    train_count: Nat
    validation_count: Nat
    metrics: dict[ID, Metric]


class Protocol(DTO):
    unit: Literal["text_instance", "frame_instance", "track_instance"]
    iou_threshold: Score | None
    uncertainty_policy: str
    seed: Nat


class Matrix(DTO):
    labels: list[ID]
    values: list[list[Nat]]


class Example(DTO):
    case_id: ID
    kind: ID
    explanation: str


class Entry(DTO):
    experiment_id: Experiment
    status: Literal["pending", "failed", "complete"]
    artifact_id: ID | None
    dataset_version: ID | None
    created_at: AwareDatetime | None


class Manifest(DTO):
    schema_version: Literal[3] = 3
    artifacts: list[Entry]


class Artifact(Entry):
    schema_version: Literal[3]
    artifact_id: ID
    dataset_version: ID
    created_at: AwareDatetime
    status: Literal["complete"]
    split_manifest_hash: Hash
    frozen_configuration_hash: Hash
    method_versions: dict[ID, str] = Field(min_length=1)
    evaluation_partition: Literal["synthetic_validation", "synthetic_test", "recorded_validation", "recorded_final_test"]
    partition_counts: dict[ID, Nat]
    machine: Machine
    dataset_composition: dict[ID, Nat]
    configuration: dict[ID, str | float | bool]
    selection: Selection | None
    calibration: Calibration | None
    ocr_benchmarks: list[Benchmark]
    tracking_results: Numbers
    sampling_results: Numbers
    verification_results: Numbers
    cross_validation: list[Fold]
    protocol: Protocol
    metrics: dict[ID, Metric]
    confusion_matrix: Matrix | None = None
    comparisons: Numbers
    latency_ms: dict[ID, Number | None]
    memory_mb: dict[ID, Number | None]
    slices: dict[ID, dict[ID, Metric]]
    sanitized_failures: list[Example]
    limitations: list[str]

    @model_validator(mode="after")
    def check(self):
        parts = {"synthetic_train", "synthetic_validation", "synthetic_test",
                 "recorded_validation", "recorded_final_test"}
        if set(self.partition_counts) != parts or not self.partition_counts[self.evaluation_partition]:
            raise ValueError("Invalid split")
        matrix = self.confusion_matrix
        if matrix and (not matrix.labels or len(matrix.labels) != len(matrix.values)
                       or any(len(row) != len(matrix.labels) for row in matrix.values)):
            raise ValueError("Invalid matrix")
        return self


def sanitized(obj):
    if isinstance(obj, dict):
        for key, value in obj.items():
            sanitized(key)
            sanitized(value)
    elif isinstance(obj, list):
        for value in obj:
            sanitized(value)
    elif isinstance(obj, str) and not re.fullmatch("[0-9a-f]{64}", obj):
        if re.search(r"(?i)(?:\+?6?0[1-9][ ()-]*\d(?:[ ()-]*\d){6,9}|\b(?:jalan|lorong|persiaran|taman|alamat|street|avenue|postcode)\b|@|[\\/]|https?:|raw_text|ocr_text|session_token)", obj):
            raise ValueError("Unsafe artifact")


def snapshot(root):
    data = json.loads((root/"manifest.json").read_bytes())
    if data["schema_version"] != 3:
        raise ValueError("Invalid registry")
    rows, files, experiments = [], {}, set()
    for item in data["experiments"]:
        row = Entry.model_validate({k: item[k] for k in Entry.model_fields})
        sanitized(row.model_dump())
        if row.experiment_id in experiments or (row.status == "complete") != bool(row.artifact_id):
            raise ValueError("Inconsistent registry")
        experiments.add(row.experiment_id)
        rows.append(row)
        if row.artifact_id is None:
            continue
        path = root/(row.artifact_id+".json")
        if path.is_symlink() or path.stat().st_size > 8*1024*1024 or row.artifact_id in files:
            raise ValueError("Invalid artifact file")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("Digest mismatch")
        artifact = Artifact.model_validate_json(raw)
        sanitized(artifact.model_dump())
        if (any(getattr(artifact, k) != getattr(row, k) for k in Entry.model_fields)
                or artifact.split_manifest_hash != item.get("split_manifest_hash", data.get("split_manifest_hash"))):
            raise ValueError("Artifact mismatch")
        files[row.artifact_id] = artifact
    return Manifest(artifacts=rows), files
