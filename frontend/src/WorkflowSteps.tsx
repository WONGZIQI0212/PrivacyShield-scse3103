import { Check } from "lucide-react";
import type { Job } from "./contracts";

const stages = [
  "Upload",
  "Analyse",
  "Review",
  "Render & verify",
  "Inspect",
  "Download",
];
const jobSteps: Record<Job["status"], number | null> = {
  queued: 1,
  validating: 1,
  analyzing: 1,
  review_required: 2,
  rendering: 3,
  verifying: 3,
  verification_review: 3,
  ready_for_confirmation: 4,
  ready: 5,
  failed: null,
  cancelled: null,
};

export function jobStep(job: Job) {
  return job.status === "review_required" && job.review_complete
    ? 3
    : jobSteps[job.status];
}

export function WorkflowSteps({ active }: { active: number | null }) {
  return (
    <ol className="workflow-steps" aria-label="Video protection workflow">
      {stages.map((stage, index) => (
        <li
          key={stage}
          aria-current={index === active ? "step" : undefined}
          className={
            active !== null && index < active ? "step-complete" : undefined
          }
        >
          <span className="step-label">
            <span className="step-marker" aria-hidden="true">
              {active !== null && index < active ? (
                <Check size={15} />
              ) : (
                index + 1
              )}
            </span>
            {stage}
          </span>
        </li>
      ))}
    </ol>
  );
}
