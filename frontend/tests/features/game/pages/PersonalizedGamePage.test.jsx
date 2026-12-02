import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import PersonalizedGamePage from "../../../../src/features/game/pages/PersonalizedGamePage.jsx";
import { jsonResponse, mockFetchSequence } from "../../../http.js";

describe("personalized game setup", () => {
  it("requires three selected questions and sends their ids to the game", async () => {
    const fetchMock = mockFetchSequence(
      jsonResponse([
        { id: 1, pergunta: "O animal é mamífero?" },
        { id: 2, pergunta: "O animal tem listras?" },
        { id: 3, pergunta: "O animal vive na água?" },
      ]),
      jsonResponse({
        gameId: "custom-1",
        question: { id: 1, text: "O animal é mamífero?" },
      }),
    );
    render(<PersonalizedGamePage onBackHome={vi.fn()} />);

    expect(await screen.findByRole("heading", { name: "Escolha as perguntas" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Limpar" }));
    expect(screen.getByRole("button", { name: "Começar partida" }).disabled).toBe(true);

    for (const question of [
      "O animal é mamífero?",
      "O animal tem listras?",
      "O animal vive na água?",
    ]) {
      fireEvent.click(screen.getByLabelText(question));
    }
    fireEvent.click(screen.getByRole("button", { name: "Começar partida" }));

    expect(await screen.findByText("O animal é mamífero?")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({
      characteristicIds: [1, 2, 3],
    });
  });
});
