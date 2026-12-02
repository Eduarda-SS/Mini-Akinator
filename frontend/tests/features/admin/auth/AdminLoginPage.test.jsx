import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import AdminLoginPage from "../../../../src/features/admin/auth/AdminLoginPage.jsx";
import { jsonResponse, mockFetchSequence } from "../../../http.js";

describe("admin login", () => {
  it("sends credentials and notifies the app after successful login", async () => {
    const onLogin = vi.fn();
    const fetchMock = mockFetchSequence(jsonResponse({ email: "admin@example.test" }));
    render(<AdminLoginPage onLogin={onLogin} onBack={vi.fn()} />);

    fireEvent.change(screen.getByLabelText("E-mail"), {
      target: { value: "admin@example.test" },
    });
    fireEvent.change(screen.getByLabelText("Senha"), {
      target: { value: "correct-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(() => expect(onLogin).toHaveBeenCalledOnce());
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/api/admin/login",
      expect.objectContaining({
        method: "POST",
        credentials: "include",
        body: JSON.stringify({ email: "admin@example.test", senha: "correct-password" }),
      }),
    );
  });

  it("shows a server rejection without invoking the success callback", async () => {
    const onLogin = vi.fn();
    mockFetchSequence(jsonResponse({ detail: "Credenciais inválidas." }, 401));
    render(<AdminLoginPage onLogin={onLogin} onBack={vi.fn()} />);

    fireEvent.change(screen.getByLabelText("E-mail"), {
      target: { value: "admin@example.test" },
    });
    fireEvent.change(screen.getByLabelText("Senha"), {
      target: { value: "wrong-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Entrar" }));

    expect((await screen.findByRole("alert")).textContent).toContain("Credenciais inválidas.");
    expect(onLogin).not.toHaveBeenCalled();
  });
});
