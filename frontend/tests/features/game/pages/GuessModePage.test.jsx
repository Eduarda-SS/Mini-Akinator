import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import GuessModePage from "../../../../src/features/game/pages/GuessModePage.jsx";
import { jsonResponse, mockFetchSequence } from "../../../http.js";

describe("guess-an-animal mode", () => {
  it("reveals a hint and records an incorrect animal guess", async () => {
    const fetchMock = mockFetchSequence(
      jsonResponse([{ id: 7, nome: "Tigre" }]),
      jsonResponse({ gameId: "guess-1", totalCaracteristicas: 4, score: 1500 }),
      jsonResponse({
        finished: false,
        hint: { text: "O animal tem listras?", answer: "Sim" },
        used: 1,
        repeated: false,
      }),
      jsonResponse({ correct: false, score: 1480, lostPoints: 20 }),
    );
    render(<GuessModePage onBackHome={vi.fn()} />);

    expect(await screen.findByRole("heading", { name: "Qual animal estou pensando?" })).toBeTruthy();
    expect(screen.getByText("1500 pontos")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Revelar característica/ }));
    expect(await screen.findByText("O animal tem listras?")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Seu palpite"), {
      target: { value: "Tig" },
    });
    fireEvent.click(await screen.findByRole("option", { name: "Tigre" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirmar palpite" }));

    expect(await screen.findByText(/perdeu 20 pontos/i)).toBeTruthy();
    expect(screen.getByText("1480 pontos")).toBeTruthy();
    expect(screen.getByRole("region", { name: "Animais já tentados" }).textContent).toContain("Tigre");
    expect(JSON.parse(fetchMock.mock.calls[3][1].body)).toEqual({
      gameId: "guess-1",
      animalId: 7,
    });
  });
});
