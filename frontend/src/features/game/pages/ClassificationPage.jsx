import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeft, Check, Layers, RotateCcw, Trophy, X } from "lucide-react";
import "../styles/GamePage.css";
import "../styles/ClassificationPage.css";
import AnimalGuessCard from "../components/AnimalGuessCard.jsx";

const API_URL = (import.meta.env.VITE_GAME_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
const OPCOES_RODADAS = [3, 5, 10];

async function requestApi(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...options.headers },
    });
  } catch {
    throw new Error(`Não foi possível acessar a API em ${API_URL}. Confirme se o backend está ativo.`);
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "Não foi possível comunicar com a API.");
  }
  return data;
}

// config (opcional): { categoria, totalRodadas, grupos }, enviada pelo modo personalizado.
// Sem config, a tela funciona como o modo Classificação normal.
export default function Classificacao({ onBackHome, config = null }) {
  const [categorias, setCategorias] = useState([]);
  const [categoriaId, setCategoriaId] = useState(config?.categoria ?? "");
  const [rodadas, setRodadas] = useState(config?.totalRodadas ?? 5);
  const [status, setStatus] = useState("setup");
  const [gameId, setGameId] = useState("");
  const [rodada, setRodada] = useState(null);
  const [resultado, setResultado] = useState(null);
  const [pontos, setPontos] = useState(0);
  const [acertos, setAcertos] = useState(0);
  const [erro, setErro] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const iniciouAutomaticamente = useRef(false);

  const categoriaAtual = categorias.find((categoria) => categoria.id === categoriaId) ?? null;

  const carregarCategorias = useCallback(async () => {
    setOcupado(true);
    setErro("");
    try {
      const dados = await requestApi("/api/classificacao/grupos");
      const lista = dados.categorias ?? [];
      setCategorias(lista);
      setCategoriaId((atual) => atual || lista[0]?.id || "");
      // Só volta para o setup se estava em erro; não sobrescreve "playing"
      setStatus((atual) => (atual === "error" ? "setup" : atual));
    } catch (requestError) {
      setErro(requestError.message);
      setStatus("error");
    } finally {
      setOcupado(false);
    }
  }, []);

  useEffect(() => {
    carregarCategorias();
  }, [carregarCategorias]);

  async function iniciarJogo() {
    if (!categoriaId) return;
    setOcupado(true);
    setErro("");
    try {
      const dados = await requestApi("/api/classificacao/start", {
        method: "POST",
        body: JSON.stringify({
          categoria: categoriaId,
          totalRodadas: rodadas,
          grupos: config?.grupos,
        }),
      });
      setGameId(dados.gameId);
      setRodada(dados.rodada);
      setResultado(null);
      setPontos(dados.pontos ?? 0);
      setAcertos(dados.acertos ?? 0);
      setStatus("playing");
    } catch (requestError) {
      setErro(requestError.message);
      setStatus("error");
    } finally {
      setOcupado(false);
    }
  }

  // Modo personalizado: inicia a partida sozinho com a configuração recebida
  useEffect(() => {
    if (!config || iniciouAutomaticamente.current) return;
    iniciouAutomaticamente.current = true;
    iniciarJogo();
  }, []);

  async function responder(grupoId) {
    if (ocupado || !rodada) return;
    setOcupado(true);
    setErro("");
    try {
      const dados = await requestApi("/api/classificacao/answer", {
        method: "POST",
        body: JSON.stringify({ gameId, grupoId }),
      });
      setResultado(dados);
      setPontos(dados.pontos ?? 0);
      setAcertos(dados.acertos ?? 0);
      setStatus("feedback");
    } catch (requestError) {
      setErro(requestError.message);
    } finally {
      setOcupado(false);
    }
  }

  function avancar() {
    if (!resultado) return;
    if (resultado.finalizado) {
      setStatus("finished");
      return;
    }
    setRodada(resultado.proximaRodada);
    setResultado(null);
    setStatus("playing");
  }

  function tentarNovamente() {
    if (config || categorias.length) {
      iniciarJogo();
    } else {
      carregarCategorias();
    }
  }

  if (status === "error") {
    return (
      <main className="game-page-shell">
        <section className="game-card error-state">
          <div className="game-topbar">
            <button type="button" className="back-button" onClick={onBackHome}>
              <ArrowLeft size={16} /> Voltar ao início
            </button>
            <div className="brand-pill">
              <Layers size={16} /> Classificação
            </div>
          </div>
          <p className="api-error" role="alert">{erro}</p>
          <button type="button" className="primary-button" onClick={tentarNovamente} disabled={ocupado}>
            Tentar novamente
          </button>
        </section>
      </main>
    );
  }

  if (status === "finished") {
    return (
      <main className="game-page-shell">
        <section className="game-card classificacao-card success-card">
          <div className="game-topbar">
            <button type="button" className="back-button" onClick={onBackHome}>
              <ArrowLeft size={16} /> Voltar ao início
            </button>
            <div className="brand-pill">
              <Trophy size={16} /> Resultado
            </div>
          </div>

          <div className="classificacao-trophy">
            <Trophy size={36} />
          </div>

          <h1>Classificação concluída!</h1>
          <p className="result-message">
            Você acertou {acertos} de {resultado?.totalRodadas ?? rodadas} animais e fez {pontos} pontos.
          </p>

          <div className="feedback-actions">
            <button type="button" className="primary-button" onClick={iniciarJogo} disabled={ocupado}>
              <RotateCcw size={16} /> Jogar de novo
            </button>
            <button type="button" className="secondary-button" onClick={onBackHome}>
              Voltar ao início
            </button>
          </div>
        </section>
      </main>
    );
  }

  if (status === "feedback" && resultado) {
    const grupo = resultado.grupoCorreto;
    return (
      <main className="game-page-shell">
        <section className="game-card classificacao-card">
          <div className="game-topbar">
            <button type="button" className="back-button" onClick={onBackHome}>
              <ArrowLeft size={16} /> Voltar ao início
            </button>
            <div className="brand-pill">
              <Layers size={16} /> Classificação
            </div>
          </div>

          <div className="classificacao-progress">
            <span>
              Rodada <strong>{resultado.rodadaConcluida}</strong> de {resultado.totalRodadas}
            </span>
            <span>
              <Trophy size={16} /> {resultado.pontos} pontos · {resultado.acertos} acerto(s)
            </span>
          </div>

          <div className={resultado.correto ? "feedback-card correct" : "feedback-card wrong"}>
            <p className="feedback-title">
              {resultado.correto ? <Check size={18} /> : <X size={18} />}
              {resultado.correto ? "Acertou!" : "Não foi essa."}
            </p>
            <h2>
              {resultado.animal.nome} é {grupo?.nome ?? "de outro grupo"}.
            </h2>
            {grupo?.descricao && <p className="small-copy">{grupo.descricao}</p>}
            {grupo?.caracteristicas?.length ? (
              <div>
                <p className="question-label">Características do grupo</p>
                <ul className="group-traits">
                  {grupo.caracteristicas.map((caracteristica) => (
                    <li key={caracteristica}>{caracteristica}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>

          {erro && <p className="api-error" role="alert">{erro}</p>}

          <div className="feedback-actions">
            <button type="button" className="primary-button" onClick={avancar} disabled={ocupado}>
              {resultado.finalizado ? "Ver resultado" : "Próxima rodada"}
            </button>
          </div>
        </section>
      </main>
    );
  }

  if (status === "playing" && rodada) {
    return (
      <main className="game-page-shell">
        <section className="game-card classificacao-card">
          <div className="game-topbar">
            <button type="button" className="back-button" onClick={onBackHome}>
              <ArrowLeft size={16} /> Voltar ao início
            </button>
            <div className="brand-pill">
              <Layers size={16} /> Classificação
            </div>
          </div>

          <div className="classificacao-progress">
            <span>
              Rodada <strong>{rodada.numero}</strong> de {rodada.total}
            </span>
            <span>
              <Trophy size={16} /> {pontos} pontos · {acertos} acerto(s)
            </span>
          </div>

          <AnimalGuessCard nome={rodada.animal.nome} label="Classifique este animal" showDescricao={false} />

          <div className="classificacao-question">
            <p className="question-label">
              {categoriaAtual?.nome ? `${categoriaAtual.nome}: qual é o grupo correto?` : "Qual é o grupo correto?"}
            </p>
            <div className="group-options">
              {rodada.opcoes.map((opcao) => (
                <button
                  key={opcao.id}
                  type="button"
                  className="group-option"
                  onClick={() => responder(opcao.id)}
                  disabled={ocupado}
                >
                  {opcao.nome}
                </button>
              ))}
            </div>
          </div>

          {erro && <p className="api-error" role="alert">{erro}</p>}
          {ocupado && <p className="small-copy" aria-live="polite">Conferindo resposta...</p>}
        </section>
      </main>
    );
  }

  // Modo personalizado: não mostra o setup do modo normal enquanto a partida carrega
  if (config && status === "setup") {
    return (
      <main className="game-page-shell">
        <section className="game-card classificacao-card" aria-live="polite">
          <p className="small-copy">Sorteando animais...</p>
        </section>
      </main>
    );
  }

  return (
    <main className="game-page-shell">
      <section className="game-card classificacao-card">
        <div className="game-topbar">
          <button type="button" className="back-button" onClick={onBackHome}>
            <ArrowLeft size={16} /> Voltar ao início
          </button>
          <div className="brand-pill">
            <Layers size={16} /> Classificação
          </div>
        </div>

        <div className="classificacao-heading">
          <span className="eyebrow accent">Modo classificação</span>
          <h1>Em qual grupo este animal se encaixa?</h1>
          <p>
            O jogo sorteia animais automaticamente a partir das características de cada grupo.
            Escolha o grupo correto e some pontos a cada acerto.
          </p>
        </div>

        <div className="category-list" role="radiogroup" aria-label="Categoria de classificação">
          {categorias.map((categoria) => {
            const selecionada = categoria.id === categoriaId;
            return (
              <button
                key={categoria.id}
                type="button"
                role="radio"
                aria-checked={selecionada}
                className="category-option"
                onClick={() => setCategoriaId(categoria.id)}
              >
                <strong>{categoria.nome}</strong>
                <span>{categoria.descricao}</span>
                <small>
                  {categoria.grupos.map((grupo) => `${grupo.nome} (${grupo.totalAnimais})`).join(" · ")}
                </small>
              </button>
            );
          })}
          {!categorias.length && <p className="small-copy">Carregando categorias...</p>}
        </div>

        <div className="classificacao-config">
          <label htmlFor="classificacao-rodadas">Quantos animais por partida</label>
          <select
            id="classificacao-rodadas"
            value={rodadas}
            onChange={(event) => setRodadas(Number(event.target.value))}
          >
            {OPCOES_RODADAS.map((valor) => (
              <option key={valor} value={valor}>{valor} animais</option>
            ))}
          </select>
        </div>

        {erro && <p className="api-error" role="alert">{erro}</p>}

        <button
          type="button"
          className="primary-button"
          onClick={iniciarJogo}
          disabled={!categoriaId || ocupado}
        >
          {ocupado ? "Sorteando animais..." : "Começar a classificar"}
        </button>
      </section>
    </main>
  );
}