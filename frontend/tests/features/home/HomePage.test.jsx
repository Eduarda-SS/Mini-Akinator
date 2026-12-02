import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import HomePage from "../../../src/features/home/HomePage.jsx";

describe("home page navigation", () => {
  it("dispatches each mode button to its matching action", () => {
    const actions = {
      onLogin: vi.fn(),
      onPlay: vi.fn(),
      onPlayAdivinha: vi.fn(),
      onPlayAdivinhaPersonalizado: vi.fn(),
      onPlayPersonalizado: vi.fn(),
      onPlayClassificacao: vi.fn(),
    };
    render(<HomePage {...actions} />);

    fireEvent.click(screen.getByRole("button", { name: "Entrar" }));
    fireEvent.click(screen.getByRole("button", { name: /Pensar em um animal/ }));
    fireEvent.click(screen.getByRole("button", { name: /^Jogar Modo Adivinha→$/ }));
    fireEvent.click(screen.getByRole("button", { name: /Jogar Modo Adivinha Personalizado/ }));
    fireEvent.click(screen.getByRole("button", { name: /Jogar Modo Personalizado/ }));
    fireEvent.click(screen.getByRole("button", { name: /Jogar Modo Classificação/ }));

    Object.values(actions).forEach((action) => expect(action).toHaveBeenCalledOnce());
  });
});
