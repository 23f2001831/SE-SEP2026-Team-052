import { AxiosError, AxiosHeaders, type AxiosAdapter, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { handle, HttpError, Paged } from "./server";
import { recordPractice } from "./practice";

const LATENCY_MS = 180;

/** Axios adapter that answers /api/v1 requests from the in-browser demo data. */
export const demoAdapter: AxiosAdapter = async (config: InternalAxiosRequestConfig) => {
  await new Promise((r) => setTimeout(r, LATENCY_MS));
  const url = new URL(config.url ?? "", "http://demo.local/");
  const path = url.pathname.replace(/^\/api\/v1/, "").replace(/\/$/, "") || "/";
  const query: Record<string, string> = Object.fromEntries(url.searchParams);
  for (const [k, v] of Object.entries((config.params ?? {}) as Record<string, unknown>)) {
    if (v !== undefined && v !== null) query[k] = String(v);
  }
  const body = typeof config.data === "string" && config.data ? JSON.parse(config.data) : config.data;
  const auth = String(AxiosHeaders.from(config.headers).get("Authorization") ?? "");
  const token = auth.replace(/^Bearer\s+/i, "");
  const method = (config.method ?? "get").toUpperCase();

  const respond = (status: number, data: unknown, headers: Record<string, string> = {}): AxiosResponse => ({
    data: structuredClone(data),
    status,
    statusText: String(status),
    headers,
    config,
    request: {},
  });

  try {
    const data = await handle(method, path, query, body, token); // file uploads are read asynchronously
    recordPractice(method, path, body); // practice mode's checklist ticks itself
    const status = method === "POST" && path === "/auth/register" ? 201 : 200;
    if (data instanceof Paged) return respond(status, data.items, data.next ? { "x-next-cursor": data.next } : {});
    return respond(status, data);
  } catch (e) {
    if (e instanceof HttpError) {
      const res = respond(e.status, { detail: e.detail });
      throw new AxiosError(e.detail, String(e.status), config, {}, res);
    }
    throw e;
  }
};
