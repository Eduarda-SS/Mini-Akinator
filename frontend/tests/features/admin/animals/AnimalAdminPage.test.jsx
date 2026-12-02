import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import AnimalAdminPage from "../../../../src/features/admin/animals/AnimalAdminPage.jsx";
import { jsonResponse, mockFetchRoutes } from "../../../http.js";

describe("animal administration", () => {
  it("filters animals and rejects a duplicate name before submitting", async () => {
    const fetchMock = mockFetchRoutes({
      "/api/admin/animais": jsonResponse([
        { id: 1, nome: "Leão", criado_em: "2026-01-01", caracteristicas: [] },
        { id: 2, nome: "Gato", criado_em: "2026-01-02", caracteristicas: [] },
      ]),
      "/api/admin/caracteristicas": jsonResponse([
        { id: 1, pergunta: "O animal é mamífero?" },
      ]),
    });
    render(<AnimalAdminPage />);

    expect(await screen.findByText("Leão")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Buscar animal"), {
      target: { value: "gato" },
    });
    expect(screen.getByText("Gato")).toBeTruthy();
    expect(screen.queryByText("Leão")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Novo animal" }));
    fireEvent.change(screen.getByLabelText("Nome"), {
      target: { value: "LEAO" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Cadastrar" }));

    expect((await screen.findByRole("alert")).textContent).toContain("Já existe um animal");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
