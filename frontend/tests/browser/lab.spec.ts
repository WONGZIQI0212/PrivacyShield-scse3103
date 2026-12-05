import { expect, test } from "@playwright/test";
import { backend } from "./helpers";
test("pending and failed experiments never show invented scores", async ({
  page,
}) => {
  await backend(page);
  await page.route("**/evaluation/manifest", (r) =>
    r.fulfill({
      json: {
        schema_version: 3,
        artifacts: [
          {
            experiment_id: "baseline_format_rules",
            status: "pending",
            artifact_id: null,
            created_at: null,
            dataset_version: null,
          },
          {
            experiment_id: "ocr_easy_rapid",
            status: "failed",
            artifact_id: null,
            created_at: null,
            dataset_version: null,
            failure_summary: "Staged test failure",
          },
        ],
      },
    }),
  );
  await page.goto("/lab");
  await expect(
    page.getByText("Pending — no measured result", { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByText("Failed — no measured result", { exact: false }),
  ).toBeVisible();
  await expect(page.getByRole("table")).toHaveCount(0);
});
test("artifact tables preserve null metrics and display provenance and partitions", async ({
  page,
}) => {
  await backend(page);
  const artifact = {
    schema_version: 3,
    artifact_id: "ui-test-artifact",
    experiment_id: "baseline_format_rules",
    created_at: "2026-12-05T00:00:00Z",
    status: "complete",
    dataset_version: "ui-test-not-measured",
    split_manifest_hash: "test-split",
    method_versions: { rules: "test" },
    evaluation_partition: "synthetic_test",
    partition_counts: {
      synthetic_train: 20,
      synthetic_validation: 5,
      synthetic_test: 2,
      recorded_validation: 0,
      recorded_final_test: 0,
    },
    frozen_configuration_hash: "test-config",
    machine: { cpu: "test-cpu", ram_gb: 8, os: "test", gpu_used: false },
    dataset_composition: { phone: 1 },
    configuration: { method: "rules" },
    selection: null,
    calibration: null,
    ocr_benchmarks: [],
    tracking_results: {},
    sampling_results: {},
    verification_results: {},
    cross_validation: [],
    protocol: {
      unit: "text_instance",
      iou_threshold: null,
      uncertainty_policy: "Uncertainty requires review",
      seed: 1,
    },
    metrics: {
      PHONE: {
        tp: 0,
        fp: 0,
        fn: 1,
        precision_denominator: 0,
        recall_denominator: 1,
        precision: null,
        recall: 0,
        f1: null,
      },
    },
    comparisons: {},
    latency_ms: { p50: 12 },
    memory_mb: { peak: 100 },
    slices: {},
    sanitized_failures: [],
    limitations: ["UI test fixture, not a measured project result"],
  };
  await page.route("**/evaluation/manifest", (r) =>
    r.fulfill({
      json: {
        schema_version: 3,
        artifacts: [
          {
            experiment_id: artifact.experiment_id,
            status: "complete",
            artifact_id: artifact.artifact_id,
            created_at: artifact.created_at,
            dataset_version: artifact.dataset_version,
          },
        ],
      },
    }),
  );
  await page.route("**/evaluation/artifacts/*", (r) =>
    r.fulfill({ json: artifact }),
  );
  await page.goto("/lab");
  await expect(
    page.getByRole("heading", { name: "Precision / recall / F1" }),
  ).toBeVisible();
  await expect(
    page
      .getByRole("row")
      .filter({ hasText: "PHONE" })
      .getByRole("cell", { name: "N/A", exact: true }),
  ).toHaveCount(2);
  await expect(
    page.getByText("UI test fixture, not a measured project result"),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Five disjoint partition counts" }),
  ).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});
test("internal experiments manifest is a schema error rather than empty results", async ({
  page,
}) => {
  await backend(page);
  await page.route("**/evaluation/manifest", (r) =>
    r.fulfill({ json: { schema_version: 3, experiments: [] } }),
  );
  await page.goto("/lab");
  await expect(page.getByRole("alert")).toContainText(
    "CONTRACT_VERSION_MISMATCH",
  );
  await expect(
    page.getByText("No published experiments were returned."),
  ).toHaveCount(0);
});
