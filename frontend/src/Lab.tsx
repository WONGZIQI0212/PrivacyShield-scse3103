import { Heading, Loading } from "./UI";
import {
  FlaskConical,
  Clock3,
  CircleAlert,
  CircleCheck,
  ChartNoAxesCombined,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api, errText } from "./api";
import type { EvaluationArtifact, EvaluationManifest } from "./contracts";
const value = (n: number | null | undefined) =>
  n === null || n === undefined
    ? "N/A"
    : Number.isInteger(n)
      ? String(n)
      : n.toFixed(4);
const label = (s: string) =>
  s
    .replaceAll("_", " ")
    .replace(/\b(ocr|ml|cpu|ram|gpu|f1)\b/gi, (word) => word.toUpperCase());
function Values({
  title,
  data,
  units = "",
}: {
  title: string;
  data: Record<string, string | number | boolean | null>;
  units?: string;
}) {
  return (
    <section>
      <h3>
        {title}
        {units ? ` (${units})` : ""}
      </h3>
      {Object.keys(data).length ? (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Measure</th>
                <th>Published value</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(data).map(([k, v]) => (
                <tr key={k}>
                  <th scope="row">{label(k)}</th>
                  <td>
                    {typeof v === "number" || v === null ? value(v) : String(v)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="mu">No published values for this section.</p>
      )}
    </section>
  );
}
function Metrics({ data }: { data: EvaluationArtifact["metrics"] }) {
  return (
    <div className="table-scroll">
      <table>
        <caption>
          Published per-class metrics and denominators. N/A is undefined, not
          zero.
        </caption>
        <thead>
          <tr>
            <th>Class / slice</th>
            <th>TP</th>
            <th>FP</th>
            <th>FN</th>
            <th>Precision</th>
            <th>Recall</th>
            <th>F1</th>
            <th>Precision denominator</th>
            <th>Recall denominator</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(data).map(([key, m]) => (
            <tr key={key}>
              <th scope="row">{key}</th>
              <td>{m.tp}</td>
              <td>{m.fp}</td>
              <td>{m.fn}</td>
              <td>{value(m.precision)}</td>
              <td>{value(m.recall)}</td>
              <td>
                {value(m.f1)}
                {m.f1 != null && (
                  <meter
                    aria-label={key + " F1"}
                    min={0}
                    max={1}
                    value={m.f1}
                  />
                )}
              </td>
              <td>{m.precision_denominator}</td>
              <td>{m.recall_denominator}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export default function Lab() {
  const [manifest, setManifest] = useState<EvaluationManifest | null>(null),
    [error, setError] = useState(""),
    [retry, setRetry] = useState(0),
    [selected, setSelected] = useState<string | null>(null),
    [artifact, setArtifact] = useState<EvaluationArtifact | null>(null),
    [artifactError, setArtifactError] = useState(""),
    [artifactRetry, setArtifactRetry] = useState(0);
  useEffect(() => {
    const abort = new AbortController();
    setError("");
    setManifest(null);
    api
      .manifest(abort.signal)
      .then((result) => {
        if (abort.signal.aborted) return;
        setManifest(result);
        setSelected(
          result.artifacts.find((e) => e.status === "complete")?.artifact_id ??
            null,
        );
      })
      .catch((e) => {
        if (!abort.signal.aborted) setError(errText(e));
      });
    return () => abort.abort();
  }, [retry]);
  useEffect(() => {
    const abort = new AbortController();
    setArtifact(null);
    setArtifactError("");
    if (selected) {
      const entry = manifest?.artifacts.find((e) => e.artifact_id === selected);
      api
        .artifact(selected, abort.signal)
        .then((result) => {
          if (abort.signal.aborted) return;
          if (
            result.artifact_id !== selected ||
            result.experiment_id !== entry?.experiment_id ||
            (entry.dataset_version !== null &&
              result.dataset_version !== entry.dataset_version)
          ) {
            setArtifactError(
              "Artifact identity/dataset does not match the manifest.",
            );
            return;
          }
          setArtifact(result);
        })
        .catch((e) => {
          if (!abort.signal.aborted) setArtifactError(errText(e));
        });
    }
    return () => abort.abort();
  }, [selected, manifest, artifactRetry]);
  return (
    <main className="page lab-page">
      <Heading title="Evaluation Lab" icon={FlaskConical}>
        Compare published experiments. Synthetic tests and held-out recordings
        are evaluated separately.
      </Heading>
      <div className="card">
        <h2>
          <ChartNoAxesCombined />
          Experiments
        </h2>
        {error ? (
          <>
            <p className="err" role="alert">
              {error}
            </p>
            <button onClick={() => setRetry((n) => n + 1)}>
              Retry manifest
            </button>
          </>
        ) : !manifest ? (
          <Loading>Loading published experiments…</Loading>
        ) : (
          <>
            {!manifest.artifacts.length && (
              <p role="status">No published experiments were returned.</p>
            )}
            <ul className="experiment-list">
              {manifest.artifacts.map((entry, i) => (
                <li key={`${entry.experiment_id}:${entry.artifact_id ?? i}`}>
                  <div className={"experiment " + entry.status}>
                    {entry.status === "pending" ? (
                      <Clock3 />
                    ) : entry.status === "failed" ? (
                      <CircleAlert />
                    ) : (
                      <CircleCheck />
                    )}
                    <div>
                      <strong>{label(entry.experiment_id)}</strong>
                      <span>
                        {entry.status === "pending"
                          ? "Pending — no measured result"
                          : entry.status === "failed"
                            ? "Failed — no measured result"
                            : "Published result"}
                      </span>
                    </div>
                  </div>
                  {entry.dataset_version && (
                    <small> · Dataset {entry.dataset_version}</small>
                  )}
                  {entry.created_at && <small> · {entry.created_at}</small>}
                  {entry.failure_summary && <p>{entry.failure_summary}</p>}
                  {entry.status === "complete" && entry.artifact_id && (
                    <button
                      aria-pressed={selected === entry.artifact_id}
                      onClick={() => setSelected(entry.artifact_id)}
                    >
                      View {label(entry.experiment_id)}
                    </button>
                  )}
                </li>
              ))}
            </ul>
            {artifactError && (
              <div role="alert" className="err">
                <p>{artifactError}</p>
                <button onClick={() => setArtifactRetry((n) => n + 1)}>
                  Retry artifact
                </button>
              </div>
            )}
            {selected && !artifact && !artifactError && (
              <Loading>Loading measured artifact…</Loading>
            )}
            {artifact && <Artifact artifact={artifact} />}
          </>
        )}
      </div>
    </main>
  );
}
function Artifact({ artifact: a }: { artifact: EvaluationArtifact }) {
  return (
    <article className="artifact">
      <h2>{label(a.experiment_id)}</h2>
      <p>
        <strong>Evaluated partition: {label(a.evaluation_partition)}</strong> ·
        Dataset {a.dataset_version} · {a.created_at}
      </p>
      <p>
        Artifact <code>{a.artifact_id}</code> · Frozen configuration{" "}
        <code>{a.frozen_configuration_hash}</code> · Split manifest{" "}
        <code>{a.split_manifest_hash}</code>
      </p>
      <p>
        CPU: {a.machine.cpu} · RAM: {a.machine.ram_gb} GB · {a.machine.os} · GPU
        used: no
      </p>
      <h3>Precision / recall / F1</h3>
      <Metrics data={a.metrics} />
      <div className="values-grid">
        <Values title="Method versions" data={a.method_versions} />
        <Values
          title="Five disjoint partition counts"
          data={a.partition_counts}
        />
        <Values title="Dataset composition" data={a.dataset_composition} />
        <Values title="Frozen configuration" data={a.configuration} />
      </div>
      <h3>Confusion matrix</h3>
      {a.confusion_matrix ? (
        <div className="table-scroll">
          <table>
            <caption>Rows/columns follow the published label order.</caption>
            <thead>
              <tr>
                <th>Published row / column</th>
                {a.confusion_matrix.labels.map((name, i) => (
                  <th key={i}>{name}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {a.confusion_matrix.values.map((row, i) => (
                <tr key={i}>
                  <th scope="row">{a.confusion_matrix!.labels[i]}</th>
                  {row.map((n, j) => (
                    <td key={j}>{n}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="mu">
          No confusion matrix supplied / not applicable to this experiment.
        </p>
      )}
      <Values title="Baseline and method comparisons" data={a.comparisons} />
      <h3>OCR engine benchmarks</h3>
      {a.ocr_benchmarks.length ? (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Engine</th>
                <th>Accuracy</th>
                <th>Box recall</th>
                <th>p50 (ms)</th>
                <th>p95 (ms)</th>
                <th>Peak memory (MiB)</th>
              </tr>
            </thead>
            <tbody>
              {a.ocr_benchmarks.map((b, i) => (
                <tr key={i}>
                  <th scope="row">{b.engine}</th>
                  <td>{value(b.accuracy)}</td>
                  <td>{value(b.box_recall)}</td>
                  <td>{value(b.latency_p50_ms)}</td>
                  <td>{value(b.latency_p95_ms)}</td>
                  <td>{value(b.peak_memory_mb)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="mu">No published OCR benchmark in this artifact.</p>
      )}
      <h3>Hyperparameter selection</h3>
      {a.selection ? (
        <>
          <p>
            Validation dataset: {a.selection.validation_dataset_version} ·
            Selected: {a.selection.selected_configuration}
          </p>
          <Values
            title="Selection candidates"
            data={a.selection.candidate_results}
          />
        </>
      ) : (
        <p className="mu">No selection record supplied for this experiment.</p>
      )}
      <h3>Grouped cross-validation</h3>
      {a.cross_validation.length ? (
        a.cross_validation.map((fold) => (
          <section key={fold.fold_id}>
            <h4>
              {fold.fold_id} · Train {fold.train_count} / validation{" "}
              {fold.validation_count}
            </h4>
            <Metrics data={fold.metrics} />
          </section>
        ))
      ) : (
        <p className="mu">
          No published cross-validation results in this artifact.
        </p>
      )}
      <h3>Calibration</h3>
      {a.calibration ? (
        <>
          <p>
            {a.calibration.metric}: {value(a.calibration.value)}
          </p>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Mean confidence</th>
                  <th>Observed frequency</th>
                  <th>Count</th>
                </tr>
              </thead>
              <tbody>
                {a.calibration.bins.map((b, i) => (
                  <tr key={i}>
                    <td>{value(b.mean_confidence)}</td>
                    <td>{value(b.observed_frequency)}</td>
                    <td>{b.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p className="mu">
          No published calibration evidence. Scores must not be interpreted as
          calibrated probabilities.
        </p>
      )}
      <div className="values-grid">
        <Values title="Tracking ablation" data={a.tracking_results} />
        <Values title="Sampling ablation" data={a.sampling_results} />
        <Values title="Verification cases" data={a.verification_results} />
        <Values title="Latency" data={a.latency_ms} units="ms" />
        <Values title="Memory" data={a.memory_mb} units="MiB" />
      </div>
      <h3>Language and condition robustness slices</h3>
      {Object.keys(a.slices).length ? (
        Object.entries(a.slices).map(([name, metrics]) => (
          <section key={name}>
            <h4>{label(name)}</h4>
            <Metrics data={metrics} />
          </section>
        ))
      ) : (
        <p className="mu">
          No published language/lighting/motion/condition breakdown in this
          artifact.
        </p>
      )}
      <h3>Evaluation protocol</h3>
      <p>
        Unit: {a.protocol.unit} · IoU threshold:{" "}
        {value(a.protocol.iou_threshold)} · Seed: {a.protocol.seed}
      </p>
      <p>{a.protocol.uncertainty_policy}</p>
      <h3>Sanitized failure examples</h3>
      {a.sanitized_failures.length ? (
        <ul>
          {a.sanitized_failures.map((f) => (
            <li key={f.case_id}>
              <strong>
                {f.case_id} · {f.kind}
              </strong>{" "}
              — {f.explanation}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mu">No published failure examples in this artifact.</p>
      )}
      <h3>Limitations</h3>
      <ul>
        {a.limitations.map((l, i) => (
          <li key={i}>{l}</li>
        ))}
      </ul>
      <p className="mu">
        All values above are displayed from this artifact. P2 does not recompute
        P1 metrics or fill missing results with zeros.
      </p>
    </article>
  );
}
