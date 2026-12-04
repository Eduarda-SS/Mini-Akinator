import { useEffect, useState } from "react";
import AdminLoginPage from "../features/admin/auth/AdminLoginPage.jsx";
import GamePage from "../features/game/pages/GamePage.jsx";
import GuessModePage from "../features/game/pages/GuessModePage.jsx";
import PersonalizedGuessPage from "../features/game/pages/PersonalizedGuessPage.jsx";
import PersonalizedClassificationPage from "../features/game/pages/PersonalizedClassificationPage.jsx";
import ClassificationPage from "../features/game/pages/ClassificationPage.jsx";
import HomePage from "../features/home/HomePage.jsx";
import { getInitialPage, withoutPageQuery } from "./navigation.js";

const ADMIN_API_URL = import.meta.env.VITE_ADMIN_API_URL ?? "http://localhost:8000";

export default function App() {
  const [page, setPage] = useState(() => getInitialPage(window.location.search));
  const [logoutError, setLogoutError] = useState("");

  function clearPageQuery() {
    window.history.replaceState(null, "", withoutPageQuery(window.location.href));
  }

  useEffect(() => {
    clearPageQuery();
  }, []);

  useEffect(() => {
    if (page !== "checkingAdmin") return undefined;
    let active = true;

    fetch(`${ADMIN_API_URL}/api/admin/session`, { credentials: "include" })
      .then((response) => {
        if (active) setPage(response.ok ? "admin" : "login");
      })
      .catch(() => {
        if (active) setPage("login");
      });

    return () => {
      active = false;
    };
  }, [page]);

  async function logout() {
    setLogoutError("");
    try {
      const response = await fetch(`${ADMIN_API_URL}/api/admin/logout`, {
        method: "POST",
        credentials: "include",
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Não foi possível encerrar a sessão.");
      }
      clearPageQuery();
      setPage("home");
    } catch (error) {
      setLogoutError(error.message || "Não foi possível encerrar a sessão administrativa.");
    }
  }

  if (page === "login") {
    return (
      <AdminLoginPage
        onBack={() => {
          clearPageQuery();
          setPage("home");
        }}
        onLogin={() => {
          clearPageQuery();
          setPage("admin");
        }}
      />
    );
  }

  if (page === "checkingAdmin") {
    return (
      <main className="page-shell" aria-live="polite">
        <p>Verificando acesso administrativo…</p>
      </main>
    );
  }

  if (page === "admin") {
    return (
      <main className="page-shell">
        <section className="login-card admin-hub" aria-labelledby="admin-title">
          <p className="eyebrow">PAINEL ADMINISTRATIVO</p>
          <h1 id="admin-title">O que deseja gerenciar?</h1>
          <p className="intro">Escolha uma área para continuar.</p>
          <nav className="admin-links" aria-label="Áreas administrativas">
            <a href="/animais.html">Gerenciar animais</a>
            <a href="/perguntas.html">Gerenciar perguntas</a>
          </nav>
          {logoutError && <p className="message error" role="alert">{logoutError}</p>}
          <button className="back-button" type="button" onClick={logout}>
            Sair do painel
          </button>
        </section>
      </main>
    );
  }

  if (page === "game") {
    return <GamePage onBackHome={() => setPage("home")} />;
  }

  if (page === "adivinha") {
    return <GuessModePage onBackHome={() => setPage("home")} />;
  }

  if (page === "adivinhaPersonalizado") {
    return <PersonalizedGuessPage onBackHome={() => setPage("home")} />;
  }

  if (page === "personalizado") {
    return <PersonalizedClassificationPage onBackHome={() => setPage("home")} />;
  }

  if (page === "classificacao") {
    return <ClassificationPage onBackHome={() => setPage("home")} />;
  }

  return (
    <HomePage
      onLogin={() => setPage("login")}
      onPlay={() => setPage("game")}
      onPlayAdivinha={() => setPage("adivinha")}
      onPlayAdivinhaPersonalizado={() => setPage("adivinhaPersonalizado")}
      onPlayPersonalizado={() => setPage("personalizado")}
      onPlayClassificacao={() => setPage("classificacao")}
    />
  );
}