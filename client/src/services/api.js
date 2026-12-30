import axios from "axios";

const rawBaseUrl = (import.meta.env.VITE_API_URL || "")
  .trim()
  .replace(/\/+$/, "");

export const api = axios.create({
  baseURL: rawBaseUrl,
  timeout: 15000,
  headers: {
    Accept: "application/json",
  },
});

api.interceptors.request.use(
  (config) => config,
  (error) => Promise.reject(error),
);

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const serverMessage = error?.response?.data?.error?.message;
    const status = error?.response?.status;
    const message =
      serverMessage ||
      (status
        ? `Request failed with status ${status}.`
        : error?.message || "Network error while contacting Tufike API.");

    const normalized = new Error(message);
    normalized.status = status ?? null;
    normalized.code = error?.response?.data?.error?.code ?? error?.code ?? null;
    normalized.raw = error;
    return Promise.reject(normalized);
  },
);

export async function fetchCounties() {
  const { data } = await api.get("/api/v1/counties");
  return data.data || [];
}

export async function fetchCategories() {
  const { data } = await api.get("/api/v1/categories");
  return data.data || [];
}

export async function fetchDestinations(params = {}) {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(
      ([, v]) => v !== "" && v !== null && v !== undefined,
    ),
  );
  const { data } = await api.get("/api/v1/destinations", {
    params: cleanParams,
  });
  return {
    items: data.data || [],
    pagination: data.pagination || {
      page: 1,
      per_page: 10,
      total: 0,
      total_pages: 0,
    },
  };
}

export function safeExternalUrl(rawUrl) {
  if (!rawUrl || typeof rawUrl !== "string") return null;
  try {
    const parsed = new URL(rawUrl.trim());
    return parsed.protocol === "http:" || parsed.protocol === "https:"
      ? parsed.toString()
      : null;
  } catch {
    return null;
  }
}

export async function fetchDestinationById(destinationId) {
  const { data } = await api.get(`/api/v1/destinations/${destinationId}`);
  return data.data;
}

export async function fetchDestinationRatings(destinationId) {
  const { data } = await api.get(
    `/api/v1/destinations/${destinationId}/ratings`,
  );
  return {
    items: data.data || [],
    summary: data.summary || { rating_avg: null, rating_count: 0 },
  };
}

export async function fetchPublishedGuides(destinationId) {
  const params = destinationId ? { destination_id: destinationId } : {};
  const { data } = await api.get("/api/v1/guides", { params });
  return data.data || [];
}
