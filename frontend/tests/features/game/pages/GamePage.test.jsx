import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../../../src/features/game/components/AnimalGuessCard.jsx", () => ({
  default: ({ nome }) => <div>{nome}</div>,
}));

import GamePage from "../../../../src/features/game/pages/GamePage.jsx";
import { jsonResponse, mockFetchSequence } from "../../../http.js";

describe("main guessing game", () => {
  it("submits answers and starts a fresh round after a rejected guess", async () => {
    const fetchMock = mockFetchSequence(
      jsonResponse({
        gameId: "game-1",
        question: { id: 1, text: "O animal é mamífero?" },
      }),
      jsonResponse({ status: "guessing", guess: { name: "Tigre" }, attempt: 1 }),
      jsonResponse({
        status: "playing",
        question: { id: 2, text: "O animal tem listras?" },
        message: "Vamos continuar com uma nova rodada de perguntas.",
      }),
    );
    render(<GamePage onBackHome={vi.fn()} />);

    expect(await screen.findByText("O animal é mamífero?")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Sim" }));
    expect(await screen.findByRole("heading", { name: "Será que acertei?" })).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    fireEvent.click(screen.getByRole("button", { name: /Errou/ }));
    expect(fetchMock).toHaveBeenCalledTimes(3);

    expect(await screen.findByText("O animal tem listras?")).toBeTruthy();
    expect(screen.getByText(/Rodada 2 · Pergunta 1/)).toBeTruthy();
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({
      gameId: "game-1",
      questionId: 1,
      answer: "yes",
    });
    expect(JSON.parse(fetchMock.mock.calls[2][1].body)).toEqual({
      gameId: "game-1",
      accepted: false,
    });
  });
});
