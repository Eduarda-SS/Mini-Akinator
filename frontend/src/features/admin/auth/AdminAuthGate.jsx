import { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_ADMIN_API_URL ?? "http://localhost:8000";

export default function AdminAuthGate({ children }) {
  const [authorized, setAuthorized] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function verifySession() {
      try {
        const response = await fetch(`${API_URL}/api/admin/session`, {
          credentials: "include",
        });
        if (response.status === 401) {
          window.location.replace("/?page=login");
          return;
        }
        if (!response.ok) {
          const data = await response.json().catch(() => ({}));
          throw new Error(data.detail || "Não foi possível verificar a sessão administrativa.");
        }
        if (active) setAuthorized(true);
      } catch (requestError) {
        if (active) setError(requestError.message || "Falha ao verificar a sessão administrativa.");
      }
    }

    verifySession();
    return () => {
      active = false;
    };
  }, []);

  if (error) {
    return (
      <main className="page-shell">
        <section className="login-card">
          <p className="message error" role="alert">{error}</p>
          <a className="back-button" href="/">Voltar ao início</a>
        </section>
      </main>
    );
  }

  if (!authorized) {
    return (
      <main className="page-shell" aria-live="polite">
        <p>Verificando acesso administrativo…</p>
      </main>
    );
  }

  return children;
}
