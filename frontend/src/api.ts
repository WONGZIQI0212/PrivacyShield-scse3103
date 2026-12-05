import { HttpApi, RequestError, type Api } from "./http";
export { RequestError as ApiFail } from "./http";
export const MOCK = import.meta.env.DEV && import.meta.env.VITE_MOCK === "1";
const real = new HttpApi();
const adapter: Promise<Api> = MOCK
  ? import("./mock").then((m) => m.createMock())
  : Promise.resolve(real);
export const api: Api = {
  health: async (...a) => (await adapter).health(...a),
  session: async (...a) => (await adapter).session(...a),
  upload: async (...a) => (await adapter).upload(...a),
  job: async (...a) => (await adapter).job(...a),
  save: async (...a) => (await adapter).save(...a),
  render: async (...a) => (await adapter).render(...a),
  verification: async (...a) => (await adapter).verification(...a),
  resolve: async (...a) => (await adapter).resolve(...a),
  confirm: async (...a) => (await adapter).confirm(...a),
  report: async (...a) => (await adapter).report(...a),
  manifest: async (...a) => (await adapter).manifest(...a),
  artifact: async (...a) => (await adapter).artifact(...a),
  cancel: async (...a) => (await adapter).cancel(...a),
};
export const errText = (e: unknown) =>
  e instanceof RequestError
    ? `${e.message} [${e.code}]${e.requestId ? ` (ref ${e.requestId})` : ""}`
    : e instanceof Error && e.name === "ZodError"
      ? "Invalid mask, decision or time range. Check the settings."
      : e instanceof Error && e.name === "AbortError"
        ? "Request stopped or timed out."
        : e instanceof Error
          ? e.message
          : "Network request failed. Check the local backend.";
export const expired = (e: unknown) =>
  e instanceof RequestError && [401, 403, 404].includes(e.status);
let localSource: string | null = null;
export function setMockSource(file?: Blob) {
  if (localSource) URL.revokeObjectURL(localSource);
  localSource = file ? URL.createObjectURL(file) : null;
}
export const sourceUrl = (id: string) =>
  MOCK ? (localSource ?? "") : `/api/v1/jobs/${encodeURIComponent(id)}/source`;
export const previewUrl = (id: string) =>
  `/api/v1/jobs/${encodeURIComponent(id)}/rendered-preview`;
export const exportUrl = (id: string) =>
  `/api/v1/jobs/${encodeURIComponent(id)}/export`;
