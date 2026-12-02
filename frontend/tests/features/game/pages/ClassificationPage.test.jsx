import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../../../src/features/game/components/AnimalGuessCard.jsx", () => ({
  default: ({ nome }) => <div>{nome}</div>,
}));

import ClassificationPage from "../../../../src/features/game/pages/ClassificationPage.jsx";
import { jsonResponse, mockFetchSequence } from "../../../http.js";

describe("classification mode", () => {
  it("scores a correct group and displays the completed game summary", async () => {
    const fetchMock = mockFetchSequence(
      jsonResponse({
        categorias: [{
          id: "classe",
          nome: "Classe biológica",
          descricao: "Classifique o animal.",
          grupos: [{ id: "mamifero", nome: "Mamífero", totalAnimais: 1 }],
        }],
      }),
      jsonResponse({
        gameId: "classification-1",
        categoria: { id: "classe", nome: "Classe biológica", descricao: "" },
        rodada: {
          numero: 1,
          total: 1,
          animal: { id: 1, nome: "Tigre" },
          opcoes: [{ id: "mamifero", nome: "Mamífero" }],
        },
        pontos: 0,
        acertos: 0,
      }),
      jsonResponse({
        correto: true,
        grupoEscolhidoId: "mamifero",
        grupoCorreto: { id: "mamifero", nome: "Mamífero", caracteristicas: [] },
        animal: { id: 1, nome: "Tigre" },
        pontos: 10,
        acertos: 1,
        rodadaConcluida: 1,
        totalRodadas: 1,
        finalizado: true,
        proximaRodada: null,
      }),
    );
    render(<ClassificationPage onBackHome={vi.fn()} />);

    expect(await screen.findByRole("button", { name: "Começar a classificar" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Começar a classificar" }));
    expect(await screen.findByText("Tigre")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Mamífero" }));

    expect(await screen.findByRole("button", { name: "Ver resultado" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Ver resultado" }));
    expect(await screen.findByRole("heading", { name: "Classificação concluída!" })).toBeTruthy();
    expect(screen.getByText("Você acertou 1 de 1 animais e fez 10 pontos.")).toBeTruthy();
    expect(JSON.parse(fetchMock.mock.calls[2][1].body)).toEqual({
      gameId: "classification-1",
      grupoId: "mamifero",
    });
  });
});
