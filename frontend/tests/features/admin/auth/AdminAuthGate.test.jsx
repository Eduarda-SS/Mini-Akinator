import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import AdminAuthGate from "../../../../src/features/admin/auth/AdminAuthGate.jsx";
import { jsonResponse, mockFetchSequence } from "../../../http.js";

describe("admin authorization gate", () => {
  it("renders protected content only after the server confirms the session", async () => {
    const fetchMock = mockFetchSequence(jsonResponse({ email: "admin@example.test" }));
    render(
      <AdminAuthGate>
        <p>Conteúdo protegido</p>
      </AdminAuthGate>,
    );

    expect(await screen.findByText("Conteúdo protegido")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/api/admin/session",
      { credentials: "include" },
    );
  });

  it("shows a clear error when the session service is unavailable", async () => {
    mockFetchSequence(jsonResponse({ detail: "Serviço indisponível." }, 503));
    render(
      <AdminAuthGate>
        <p>Conteúdo protegido</p>
      </AdminAuthGate>,
    );

    expect((await screen.findByRole("alert")).textContent).toContain("Serviço indisponível.");
    expect(screen.queryByText("Conteúdo protegido")).toBeNull();
  });
});
