import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import QuestionAdminPage from "../../../../src/features/admin/questions/QuestionAdminPage.jsx";
import { jsonResponse, mockFetchRoutes } from "../../../http.js";

describe("question administration", () => {
  it("searches without accents and blocks a duplicate question", async () => {
    const fetchMock = mockFetchRoutes({
      "/api/admin/caracteristicas": jsonResponse([
        { id: 1, pergunta: "É mamífero?", total_animais: 3, criado_em: "2026-01-01" },
        { id: 2, pergunta: "Vive na água?", total_animais: 1, criado_em: "2026-01-02" },
      ]),
    });
    render(<QuestionAdminPage onBack={vi.fn()} />);

    expect(await screen.findByText("É mamífero?")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Buscar pergunta"), {
      target: { value: "mamifero" },
    });
    expect(screen.getByText("É mamífero?")).toBeTruthy();
    expect(screen.queryByText("Vive na água?")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Nova pergunta" }));
    fireEvent.change(screen.getByLabelText("Pergunta"), {
      target: { value: "E mamifero?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Cadastrar" }));

    expect((await screen.findByRole("alert")).textContent).toContain("Já existe uma pergunta");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
