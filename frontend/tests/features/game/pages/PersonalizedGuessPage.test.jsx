import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import PersonalizedGuessPage from "../../../../src/features/game/pages/PersonalizedGuessPage.jsx";
import { jsonResponse, mockFetchSequence } from "../../../http.js";

describe("personalized guess-an-animal mode", () => {
  it("starts at 1500 points and loses 20 for an incorrect guess", async () => {
    mockFetchSequence(
      jsonResponse([
        { id: 1, nome: "Tigre" },
        { id: 2, nome: "Leão" },
      ]),
      jsonResponse({
        gameId: "custom-guess-1",
        totalCaracteristicas: 4,
        score: 1500,
      }),
      jsonResponse({ correct: false, score: 1480, lostPoints: 20 }),
    );
    render(<PersonalizedGuessPage onBackHome={vi.fn()} />);

    fireEvent.click(screen.getByRole("button", { name: "Começar partida" }));

    expect(await screen.findByRole("heading", { name: "Qual animal estou pensando?" })).toBeTruthy();
    expect(screen.getByText("1500 pontos")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Seu palpite"), {
      target: { value: "Lea" },
    });
    fireEvent.click(await screen.findByRole("option", { name: "Leão" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirmar palpite" }));

    expect(await screen.findByText(/perdeu 20 pontos/i)).toBeTruthy();
    expect(screen.getByText("1480 pontos")).toBeTruthy();
  });
});
