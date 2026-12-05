// Canonical browser DTOs inferred from the contract-v3 runtime schemas.
export type {
  Box,
  Job,
  Mask,
  Detection,
  DetectionReview,
  Review,
  Health,
  CaptureRiskEvent,
  LiveResult,
  LiveDetection,
  ScanMetadata,
  VerificationResult,
  PrivacySafetyReport,
  EvaluationArtifact,
  EvaluationManifest,
} from "./contracts";
import type { Job, Mask, Detection, PrivacySafetyReport } from "./contracts";
export type Category = Detection["category"];
export type MaskStyle = Mask["style"];
export type JobStatus = Job["status"];
export type VerificationStatus = Job["verification"]["status"];
export type ReviewStatus = Detection["review_status"];
export type VideoMeta = NonNullable<Job["video"]>;
export type ReviewInterval = Job["review_intervals"][number];
export type MaskKeyframe = Mask["keyframes"][number];
export type Evidence = Detection["evidence"][number];
export type Report = PrivacySafetyReport;
