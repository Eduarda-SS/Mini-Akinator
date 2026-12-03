import { useEffect, useState } from "react";
import { ArrowLeft, Layers, SlidersHorizontal } from "lucide-react";
import "../styles/GamePage.css";
import "../styles/ClassificationPage.css";
import "../styles/PersonalizedGamePage.css";
import ClassificationPage from "./ClassificationPage.jsx";

const API_URL = (import.meta.env.VITE_GAME_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
const MIN_GROUPS = 2;
const ROUND_OPTIONS = [3, 5, 10, 15, 20];

function groupsWithAnimals(category) {
  return (category?.grupos ?? []).filter((group) => group.totalAnimais > 0);
}

export default function PersonalizedClassificationPage({ onBackHome }) {
  const [categories, setCategories] = useState([]);
  const [categoryId, setCategoryId] = useState("");
  const [selections, setSelections] = useState({});
  const [rounds, setRounds] = useState(5);
  const [status, setStatus] = useState("loading"); // loading | setup | error | playing
  const [error, setError] = useState("");

  const category = categories.find((item) => item.id === categoryId) ?? null;
  const availableGroups = groupsWithAnimals(category);
  const selected = selections[categoryId] ?? new Set();
  const enough = selected.size >= MIN_GROUPS;

async function loadCategories() {
    setStatus("loading");
    setError("");
    try {
        const response = await fetch(`${API_URL}/api/classificacao/grupos`);
        if (!response.ok) throw new Error();
        const data = await response.json();
        const list = data.categorias ?? [];
        setCategories(list);
        setCategoryId(list[0]?.id ?? "");
        // Cada categoria começa com todos os grupos marcados
        setSelections(
        Object.fromEntries(
            list.map((item) => [item.id, new Set(groupsWithAnimals(item).map((group) => group.id))]),
        ),
        );
        setStatus("setup");
    } catch {
        setError(`Não foi possível carregar os grupos em ${API_URL}. Confirme se o backend está ativo.`);
        setStatus("error");
    }
}

    useEffect(() => {
    loadCategories();
}, []);

function chooseCategory(id) {
    setCategoryId(id); // só troca a categoria; a seleção de cada uma fica guardada
}

function updateSelected(next) {
    setSelections((current) => ({ ...current, [categoryId]: next }));
}

function toggle(id) {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    updateSelected(next);
}

  if (status === "playing") {
    return (
      <ClassificationPage
        onBackHome={onBackHome}
        config={{ categoria: categoryId, totalRodadas: rounds, grupos: [...selected] }}
      />
    );
  }

  return (
    <main className="game-page-shell">
      <section className="game-card classificacao-card">
        <div className="game-topbar">
          <button type="button" className="back-button" onClick={onBackHome}>
            <ArrowLeft size={16} /> Voltar ao início
          </button>
          <div className="brand-pill"><Layers size={16} /> Personalizado</div>
        </div>

        {status === "loading" && <p className="small-copy" aria-live="polite">Carregando grupos...</p>}

        {status === "error" && (
          <>
            <p className="api-error" role="alert">{error}</p>
            <button type="button" className="primary-button" onClick={loadCategories}>Tentar novamente</button>
          </>
        )}

        {status === "setup" && (
          <>
            <div className="classificacao-heading">
              <span className="eyebrow accent">Classificação personalizada</span>
              <h1>Monte a sua partida</h1>
              <p>
                Escolha a categoria, os grupos que podem aparecer como opção e quantos animais quer
                classificar. Selecione pelo menos {MIN_GROUPS} grupos.
              </p>
            </div>

            <div className="category-list" role="radiogroup" aria-label="Categoria de classificação">
              {categories.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  role="radio"
                  aria-checked={item.id === categoryId}
                  className="category-option"
                  onClick={() => chooseCategory(item.id)}
                >
                  <strong>{item.nome}</strong>
                  <span>{item.descricao}</span>
                </button>
              ))}
            </div>

            <div className="personalizado-toolbar">
              <span><SlidersHorizontal size={16} /> {selected.size} de {availableGroups.length} grupos</span>
              <div>
                <button
                  type="button"
                  className="ghost-button"
                  onClick={() => updateSelected(new Set(availableGroups.map((group) => group.id)))}
                >
                  Marcar todos
                </button>
                <button type="button" className="ghost-button" onClick={() => updateSelected(new Set())}>
                  Limpar
                </button>
              </div>
            </div>

            <ul className="personalizado-list">
              {availableGroups.map((group) => (
                <li key={group.id}>
                  <label className={selected.has(group.id) ? "personalizado-item checked" : "personalizado-item"}>
                    <input type="checkbox" checked={selected.has(group.id)} onChange={() => toggle(group.id)} />
                    <span>{group.nome} ({group.totalAnimais} animais)</span>
                  </label>
                </li>
              ))}
            </ul>

            <div className="classificacao-config">
              <label htmlFor="personalizado-rodadas">Quantos animais por partida</label>
              <select
                id="personalizado-rodadas"
                value={rounds}
                onChange={(event) => setRounds(Number(event.target.value))}
              >
                {ROUND_OPTIONS.map((value) => (
                  <option key={value} value={value}>{value} animais</option>
                ))}
              </select>
            </div>

            {!enough && (
              <p className="status-message" role="status">
                Faltam {MIN_GROUPS - selected.size} grupo(s) para começar.
              </p>
            )}

            <button type="button" className="primary-button" disabled={!enough} onClick={() => setStatus("playing")}>
              Começar a classificar
            </button>
          </>
        )}
      </section>
    </main>
  );
}