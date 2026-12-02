import { vi } from "vitest";

export function jsonResponse(data, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  };
}

export function mockFetchSequence(...responses) {
  const pendingResponses = [...responses];
  const fetchMock = vi.fn(async () => {
    const response = pendingResponses.shift();
    if (!response) throw new Error("Unexpected fetch call in test.");
    return response;
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export function mockFetchRoutes(routes) {
  const fetchMock = vi.fn(async (url, options = {}) => {
    const pathname = new URL(url, "http://localhost").pathname;
    const handler = routes[pathname];
    if (!handler) throw new Error(`Unexpected request to ${pathname}`);
    return typeof handler === "function" ? handler(options) : handler;
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
