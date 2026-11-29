import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  Sun,
  Moon,
  ChevronDown,
  LogOut,
  UserRound,
  LayoutDashboard,
  CalendarDays,
  ChartNoAxesCombined,
  Plus,
} from "lucide-react";
import { api, setCsrf, go } from "./data";
import { ErrorBox, Loading } from "./ui";
import { Home, History, Detail } from "./sessions";
import { Editor } from "./editor";
import { Statistics, Profile } from "./personal";
import "./style.css";
function App() {
  const [user, setUser] = useState<any>(null),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(""),
    [route, setRoute] = useState(location.hash.slice(1) || "/"),
    [dark, setDark] = useState(
      localStorage.getItem("cardiolab-theme") === "dark",
    );
  const refresh = async () => {
    try {
      const u = await api("/me");
      setUser(u);
      setCsrf(u.csrf);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => {
    refresh();
    const routeChanged = () => {
      setRoute(location.hash.slice(1) || "/");
      window.scrollTo(0, 0);
    };
    const expired = () => {
      setUser(null);
      setError("La sessió ha caducat. Torna a identificar-te.");
    };
    window.addEventListener("hashchange", routeChanged);
    window.addEventListener("session-expired", expired);
    return () => {
      window.removeEventListener("hashchange", routeChanged);
      window.removeEventListener("session-expired", expired);
    };
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("cardiolab-theme", dark ? "dark" : "light");
  }, [dark]);
  async function signIn(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    const f = new FormData(e.currentTarget);
    try {
      const r = await api("/login", {
        method: "POST",
        body: JSON.stringify(Object.fromEntries(f)),
      });
      setCsrf(r.csrf);
      await refresh();
    } catch (e: any) {
      setError(e.message);
    }
  }
  async function logout() {
    try {
      await api("/logout", { method: "POST" });
      setUser(null);
      setError("");
    } catch (e: any) {
      setError(e.message);
    }
  }
  if (loading)
    return (
      <main className="login-layout">
        <Loading />
      </main>
    );
  if (!user)
    return (
      <main className="login-layout">
        <div className="login-art">
          <a className="brand" href="#/">
            <Activity />
            CardioLab
            <span className="brand-dot" />
          </a>
          <div>
            <p className="eyebrow">El teu espai d’entrenament</p>
            <h1>
              Cada sessió
              <br />
              explica una part
              <br />
              del teu progrés.
            </h1>
            <p>Registra. Observa. Avança al teu ritme.</p>
            <div className="decorative-pulse" aria-hidden="true">
              <Activity size={180} strokeWidth={0.7} />
            </div>
          </div>
          <p className="small">Historial privat · Dades amb context</p>
        </div>
        <div className="login-form panel">
          <p className="eyebrow">Benvingut a CardioLab</p>
          <h2>Inicia la sessió</h2>
          <p className="muted">
            Accedeix al teu historial i segueix la teva evolució.
          </p>
          <ErrorBox text={error} />
          <form onSubmit={signIn} noValidate>
            <label>
              Nom d’usuari
              <input name="username" autoComplete="username" required />
            </label>
            <label>
              Contrasenya
              <input
                name="password"
                type="password"
                autoComplete="current-password"
                required
              />
            </label>
            <button className="primary full" type="submit">
              Entra a CardioLab
            </button>
          </form>
          <p className="muted small">
            Compte privat. El restabliment de la contrasenya es fa des de la
            consola del servidor.
          </p>
        </div>
      </main>
    );
  const current = route.startsWith("/stats")
    ? "stats"
    : route.startsWith("/workouts")
      ? "workouts"
      : "home";
  return (
    <>
      <a href="#main" className="skip-link">
        Salta al contingut
      </a>
      <header className="site-header">
        <div className="header-inner">
          <a href="#/" className="brand">
            <Activity />
            CardioLab
            <span className="brand-dot" />
          </a>
          <div className="header-actions">
            <button
              className="icon-button"
              onClick={() => setDark(!dark)}
              aria-label={dark ? "Activa el tema clar" : "Activa el tema fosc"}
            >
              {dark ? <Sun size={20} /> : <Moon size={20} />}
            </button>
            <details className="user-menu">
              <summary>
                <span className="avatar">{user.first_name.slice(0, 1)}</span>
                <span className="user-name">
                  {user.first_name} {user.last_name}
                </span>
                <ChevronDown size={16} />
              </summary>
              <div className="dropdown">
                <a href="#/profile">
                  <UserRound size={16} />
                  Dades d’usuari
                </a>
                <button onClick={logout}>
                  <LogOut size={16} />
                  Tanca la sessió
                </button>
              </div>
            </details>
          </div>
        </div>
        <nav className="main-nav" aria-label="Navegació principal">
          {[
            ["/", "home", "Inici", LayoutDashboard],
            ["/workouts", "workouts", "Entrenaments", CalendarDays],
            ["/stats", "stats", "Estadístiques", ChartNoAxesCombined],
          ].map(([path, key, label, Icon]: any) => (
            <a
              key={key}
              href={`#${path}`}
              aria-current={current === key ? "page" : undefined}
            >
              <Icon size={18} />
              {label}
            </a>
          ))}
        </nav>
      </header>
      <main
        id="main"
        className={user.initialized ? "main-container" : "main-container initial-profile"}
      >
        <ErrorBox text={error} />
        {!user.initialized ? (
          <Profile user={user} refresh={refresh} initial />
        ) : route === "/profile" ? (
          <Profile user={user} refresh={refresh} />
        ) : route === "/register" ? (
          <Editor key={route} />
        ) : route.match(/^\/workouts\/[^/]+\/edit$/) ? (
          <Editor key={route} identifier={route.split("/")[2]} />
        ) : route.startsWith("/workouts/") ? (
          <Detail identifier={route.split("/")[2]} />
        ) : route === "/workouts" ? (
          <History />
        ) : route === "/stats" ? (
          <Statistics refresh={refresh} />
        ) : (
          <Home user={user} refresh={refresh} />
        )}
      </main>
      <footer className="site-footer">
        <span>CardioLab</span>
        <span>El teu progrés, amb perspectiva.</span>
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
