import { z } from "zod";
import {
  apiErrorSchema,
  captureEventSchema,
  evaluationArtifactSchema,
  evaluationManifestSchema,
  healthSchema,
  jobSchema,
  reportSchema,
  reviewSchema,
  verificationSchema,
  type Review,
  type CaptureRiskEvent,
} from "./contracts";
export class RequestError extends Error {
  constructor(
    public code: string,
    message: string,
    public status = 0,
    public requestId?: string,
  ) {
    super(message);
  }
}
export const validate = <T>(schema: z.ZodType<T>, value: unknown): T => {
  const r = schema.safeParse(value);
  if (!r.success)
    throw new RequestError(
      "CONTRACT_VERSION_MISMATCH",
      "Response does not match contract v3. Check backend compatibility.",
    );
  return r.data;
};
export async function response<T>(
  r: Response,
  schema: z.ZodType<T>,
): Promise<T> {
  const value: unknown = await r.json().catch(() => null);
  if (!r.ok) {
    const e = apiErrorSchema.safeParse(
      (value as { error?: unknown } | null)?.error,
    );
    if (e.success)
      throw new RequestError(
        e.data.code,
        e.data.message,
        r.status,
        e.data.request_id,
      );
    throw new RequestError(
      "HTTP_ERROR",
      `Server request failed (${r.status}).`,
      r.status,
    );
  }
  return validate(schema, value);
}
const created = z.object({ job_id: z.uuid(), status: z.literal("queued") });
export const saved = z
  .object({ revision: z.number().int().nonnegative(), job: jobSchema })
  .refine((v) => v.revision === v.job.revision);
const jid = (id: string) => `/jobs/${encodeURIComponent(z.uuid().parse(id))}`;
export type UploadOptions = {
  sampling?: "fixed" | "fixed2" | "adaptive";
  signal?: AbortSignal;
  onProgress?: (p: number) => void;
  capture_events?: CaptureRiskEvent[];
};
export class HttpApi {
  async request<T>(path: string, schema: z.ZodType<T>, init: RequestInit = {}) {
    const signal = init.signal
      ? AbortSignal.any([init.signal, AbortSignal.timeout(15000)])
      : AbortSignal.timeout(15000);
    return response(
      await fetch("/api/v1" + path, {
        ...init,
        signal,
        credentials: "same-origin",
        cache: "no-store",
      }),
      schema,
    );
  }
  health(signal?: AbortSignal) {
    return this.request("/health", healthSchema, { signal });
  }
  async session(signal?: AbortSignal) {
    await this.request(
      "/session",
      z.object({ session_ready: z.literal(true) }),
      { signal },
    );
  }
  async upload(file: File, options: UploadOptions = {}) {
    await this.health(options.signal);
    await this.session(options.signal);
    const data = new FormData();
    data.append("file", file);
    if (options.capture_events)
      data.append(
        "capture_events",
        JSON.stringify(
          z.array(captureEventSchema).parse(options.capture_events),
        ),
      );
    return new Promise<string>((resolve, reject) => {
      const xhr = new XMLHttpRequest(),
        abort = () => xhr.abort(),
        clean = () => options.signal?.removeEventListener("abort", abort);
      const query = options.sampling && options.sampling !== "fixed"
        ? "?sampling=" + options.sampling : "";
      xhr.open("POST", "/api/v1/jobs" + query);
      xhr.timeout = 120000;
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) options.onProgress?.(e.loaded / e.total);
      };
      xhr.onload = () => {
        clean();
        void response(
          new Response(xhr.responseText, { status: xhr.status }),
          created,
        ).then((v) => resolve(v.job_id), reject);
      };
      xhr.onerror = () => {
        clean();
        reject(
          new RequestError(
            "NETWORK_ERROR",
            "Upload connection lost. The server may have received it; check before retrying.",
          ),
        );
      };
      xhr.ontimeout = () => {
        clean();
        reject(
          new RequestError(
            "UPLOAD_TIMEOUT",
            "Upload timed out. Check the server before retrying.",
          ),
        );
      };
      xhr.onabort = () => {
        clean();
        reject(new DOMException("Transfer stopped", "AbortError"));
      };
      options.signal?.addEventListener("abort", abort, { once: true });
      if (options.signal?.aborted) {
        clean();
        reject(new DOMException("Transfer stopped", "AbortError"));
        return;
      }
      xhr.send(data);
    });
  }
  async job(id: string, signal?: AbortSignal) {
    return this.sameJob(id, await this.request(jid(id), jobSchema, { signal }));
  }
  async save(id: string, review: Review) {
    const result = await this.request(jid(id) + "/review", saved, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(reviewSchema.parse(review)),
    });
    this.sameJob(id, result.job);
    if (result.revision <= review.revision)
      throw new RequestError(
        "REVISION_CONFLICT",
        "Server did not acknowledge a newer revision.",
        409,
      );
    return result;
  }
  async render(id: string, revision: number) {
    return this.sameJob(
      id,
      await this.mutate(jid(id) + "/render", jobSchema, { revision }),
    );
  }
  verification(id: string, signal?: AbortSignal) {
    return this.request(jid(id) + "/verification", verificationSchema, {
      signal,
    });
  }
  async resolve(
    id: string,
    revision: number,
    issue_ids: string[],
    action: "re_edit" | "dismiss_false_positive",
    note: string,
  ) {
    return this.sameJob(
      id,
      await this.mutate(jid(id) + "/verification/resolve", jobSchema, {
        revision,
        issue_ids,
        action,
        note,
      }),
    );
  }
  async confirm(id: string, revision: number) {
    return this.sameJob(
      id,
      await this.mutate(jid(id) + "/confirm", jobSchema, {
        revision,
        confirm_reviewed: true,
      }),
    );
  }
  async report(id: string, signal?: AbortSignal) {
    const report = await this.request(jid(id) + "/report", reportSchema, {
      signal,
    });
    if (report.job_id !== id)
      throw new RequestError(
        "CONTRACT_VERSION_MISMATCH",
        "Report identity does not match the requested job.",
      );
    return report;
  }
  manifest(signal?: AbortSignal) {
    return this.request("/evaluation/manifest", evaluationManifestSchema, {
      signal,
    });
  }
  artifact(id: string, signal?: AbortSignal) {
    return this.request(
      "/evaluation/artifacts/" + encodeURIComponent(id),
      evaluationArtifactSchema,
      { signal },
    );
  }
  async cancel(id: string) {
    const r = await fetch("/api/v1" + jid(id), {
      method: "DELETE",
      credentials: "same-origin",
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    if (r.status !== 204) await response(r, z.never());
  }
  private mutate<T>(path: string, schema: z.ZodType<T>, body: unknown) {
    return this.request(path, schema, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  }
  private sameJob(id: string, job: z.infer<typeof jobSchema>) {
    if (job.job_id !== id)
      throw new RequestError(
        "CONTRACT_VERSION_MISMATCH",
        "Response identity does not match the requested job.",
      );
    return job;
  }
}
export type Api = Pick<
  HttpApi,
  | "health"
  | "session"
  | "upload"
  | "job"
  | "save"
  | "render"
  | "verification"
  | "resolve"
  | "confirm"
  | "report"
  | "manifest"
  | "artifact"
  | "cancel"
>;
