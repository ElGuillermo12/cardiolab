import React, { useCallback, useEffect, useRef, useState } from "react";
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
  UsersRound,
} from "lucide-react";
import { api, ApiError, setCsrf, go } from "./data";
import { Empty, ErrorBox, Loading, useLoad } from "./ui";
import { Home, History, Detail } from "./sessions";
import { Editor } from "./editor";
import { Statistics, Profile, CoachProfile, type SportProfile } from "./personal";
import { SportContext } from "./sport";
import { Users } from "./users";
import "./style.css";

type Person = { id: number; username: string; first_name: string; last_name: string };
type Identity = Person & {
  role: "admin" | "athlete" | "coach" | "guest";
  initialized: boolean;
  athletes?: Person[];
};
const nameOf = (person: Person) =>
  [person.first_name, person.last_name].filter(Boolean).join(" ") || person.username;

function Sports({ user, path, refresh }: { user: Identity; path: string; refresh: () => void }) {
  if (user.role === "coach" && path === "/profile") {
    return <CoachProfile refresh={refresh} />;
  }
  return user.role === "athlete" ? (
    !user.initialized ? <Profile user={user} refresh={refresh} initial />
    : path === "/profile" ? <Profile user={user} refresh={refresh} />
    : path === "/register" ? <Editor key={path} />
    : path.match(/^\/workouts\/[^/]+\/edit$/) ? <Editor key={path} identifier={path.split("/")[2]} />
    : <SportPages user={user} path={path} refresh={refresh} />
  ) : (
    <ReadOnlySports path={path} refresh={refresh} />
  );
}

function ReadOnlySports({ path, refresh }: { path: string; refresh: () => void }) {
  const { data: profile, error } = useLoad<SportProfile>("/sport-profile");
  if (!profile) return error ? <ErrorBox text={error} /> : <Loading />;
  if (path === "/profile" || path === "/register" || path.endsWith("/edit")) {
    return <Empty title="Accés de només lectura">Utilitza el menú per consultar les dades esportives.</Empty>;
  }
  return <SportPages user={profile} path={path} refresh={refresh} />;
}

function SportPages({ user, path, refresh }: { user: any; path: string; refresh: () => void }) {
  if (path.startsWith("/workouts/")) return <Detail key={path} identifier={path.split("/")[2]} />;
  if (path === "/workouts") return <History />;
  if (path === "/stats") return <Statistics refresh={refresh} referenceDate={user.sample_date || undefined} />;
  return <Home user={user} refresh={refresh} />;
}

function App() {
  const [user, setUser] = useState<Identity | null>(null),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(""),
    [route, setRoute] = useState(location.hash.slice(1) || "/"),
    [selected, setSelected] = useState<number>(),
    [dark, setDark] = useState(
      localStorage.getItem("cardiolab-theme") === "dark",
    );
  const refreshNumber = useRef(0);
  const refresh = useCallback(async () => {
    const request = ++refreshNumber.current;
    try {
      const u = await api("/me");
      if (request !== refreshNumber.current) return;
      setUser(u);
      setCsrf(u.csrf);
    } catch (error) {
      if (request === refreshNumber.current && error instanceof ApiError && error.status === 401) {
        setUser(null);
        setCsrf("");
      }
    } finally {
      if (request === refreshNumber.current) setLoading(false);
    }
  }, []);
  useEffect(() => {
    refresh();
    const routeChanged = () => {
      setRoute(location.hash.slice(1) || "/");
      window.scrollTo(0, 0);
    };
    const expired = () => {
      refreshNumber.current++;
      setUser(null);
      setLoading(false);
      setCsrf("");
      setError("La sessió ha caducat. Torna a identificar-te.");
    };
    window.addEventListener("hashchange", routeChanged);
    window.addEventListener("session-expired", expired);
    return () => {
      window.removeEventListener("hashchange", routeChanged);
      window.removeEventListener("session-expired", expired);
    };
  }, [refresh]);
  const activeRole = user?.role;
  const [path, query] = route.split("?", 2);
  const linkedId = activeRole === "coach" && path.startsWith("/workouts/")
    ? new URLSearchParams(query).get("athlete_id") : null;
  const linked = user?.athletes?.find((athlete) => String(athlete.id) === linkedId);
  useEffect(() => {
    if (linked) setSelected(linked.id);
  }, [linked]);
  useEffect(() => {
    if (!activeRole) return;
    window.addEventListener("focus", refresh);
    const timer = window.setInterval(refresh, 30000);
    return () => {
      window.removeEventListener("focus", refresh);
      window.clearInterval(timer);
    };
  }, [activeRole, refresh]);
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
      setSelected(undefined);
      go(r.role === "admin" ? "/users" : "/");
      setCsrf(r.csrf);
      await refresh();
    } catch (e: any) {
      setError(e.message);
    }
  }
  async function logout() {
    try {
      await api("/logout", { method: "POST" });
      refreshNumber.current++;
      setCsrf("");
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
            Compte privat. Si has perdut l’accés, contacta amb l’administrador.
          </p>
        </div>
      </main>
    );
  const isCoach = user.role === "coach";
  const isAdmin = user.role === "admin";
  const roster = user.athletes ?? [];
  const athlete = linked ?? roster.find((item) => item.id === selected) ?? roster[0];
  const unavailableLink = linkedId !== null && !linked;
  const current = path === "/profile"
    ? "profile"
    : path.startsWith("/stats")
      ? "stats"
      : path.startsWith("/workouts")
        ? "workouts"
        : "home";
  return (
    <>
      <a href="#main" className="skip-link">
        Salta al contingut
      </a>
      <header className="site-header">
        <div className="header-inner">
          <a href={isAdmin ? "#/users" : "#/"} className="brand">
            <Activity />
            CardioLab
            <span className="brand-dot" />
          </a>
          <div className="header-actions">
            {isCoach && athlete && (
              <label className="athlete-selector">
                <span>Entrenant a</span>
                <select
                  value={athlete.id}
                  onChange={(event) => {
                    setSelected(Number(event.target.value));
                    if (path.startsWith("/workouts/")) {
                      setRoute("/workouts");
                      go("/workouts");
                    }
                  }}
                >
                  {roster.map((item) => <option key={item.id} value={item.id}>{nameOf(item)} ({item.username})</option>)}
                </select>
              </label>
            )}
            <button
              className="icon-button"
              onClick={() => setDark(!dark)}
              aria-label={dark ? "Activa el tema clar" : "Activa el tema fosc"}
            >
              {dark ? <Sun size={20} /> : <Moon size={20} />}
            </button>
            <details className="user-menu">
              <summary>
                <span className="avatar">{nameOf(user).slice(0, 1).toUpperCase()}</span>
                <span className="user-name">
                  {nameOf(user)}
                </span>
                <ChevronDown size={16} />
              </summary>
              <div className="dropdown">
                {user.role === "athlete" && <a href="#/profile">
                  <UserRound size={16} />
                  Dades d’usuari
                </a>}
                <button onClick={logout}>
                  <LogOut size={16} />
                  Tanca la sessió
                </button>
              </div>
            </details>
          </div>
        </div>
        <nav className={isCoach && athlete ? "main-nav coach-nav" : "main-nav"} aria-label="Navegació principal">
          {(isAdmin ? [["/users", "users", "Usuaris", UsersRound]] : [
            ["/", "home", "Inici", LayoutDashboard],
            ["/workouts", "workouts", "Entrenaments", CalendarDays],
            ["/stats", "stats", "Estadístiques", ChartNoAxesCombined],
            ...(isCoach && athlete ? [["/profile", "profile", "Perfil esportiu", UserRound]] : []),
          ]).map(([path, key, label, Icon]: any) => (
            <a
              key={key}
              href={`#${path}`}
              aria-current={(isAdmin || current === key) ? "page" : undefined}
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
        {user.role === "guest" && <p className="notice">Mostra amb dades fictícies · Només lectura</p>}
        {isAdmin ? <Users /> : isCoach && !athlete ? (
          <Empty title="Encara no tens esportistes assignats">
            L’administrador et pot assignar els esportistes que pots consultar.
          </Empty>
        ) : unavailableLink ? (
          <Empty title="Aquest entrenament no està disponible">
            <a className="button secondary" href="#/workouts">Torna a Entrenaments</a>
          </Empty>
        ) : (
          <SportContext.Provider
            key={`${user.id}:${user.role}:${athlete?.id ?? ""}`}
            value={{ readOnly: user.role !== "athlete", athleteId: athlete?.id, onDenied: refresh }}
          >
            <Sports user={user} path={path} refresh={refresh} />
          </SportContext.Provider>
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
