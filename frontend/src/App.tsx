import { useEffect, useState } from "react";
import { FaArrowRightFromBracket, FaBoxesStacked, FaChartLine, FaChevronLeft, FaChevronRight, FaComments, FaFileLines, FaUser } from "react-icons/fa6";
import { TahiryMark } from "./components/TahiryMark";
import { AssistantPage } from "./pages/AssistantPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { InventoryPage } from "./pages/InventoryPage";
import { LoginPage } from "./pages/LoginPage";
import { ApiError, loadSession, logout, sessionExpired } from "./services/api";
import type { Account } from "./services/api";
import type { Passage } from "./types/api";

const navigation = [
  { id: "assistant", label: "Assistant", icon: FaComments },
  { id: "inventory", label: "Inventaire", icon: FaBoxesStacked },
  { id: "documents", label: "Documents", icon: FaFileLines },
] as const;

type Page = typeof navigation[number]["id"];

function Workspace({ onSignOut }: { onSignOut: () => Promise<void> }) {
  const [page, setPage] = useState<Page>("assistant");
  const [selected, setSelected] = useState<Passage>();
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState("");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [pendingImportId, setPendingImportId] = useState<string>();

  useEffect(() => {
    function navigate(event: Event) { setPage((event as CustomEvent<Page>).detail); }
    function openImport(event: Event) { setPendingImportId((event as CustomEvent<string>).detail); setPage("assistant"); }
    window.addEventListener("tahiry-navigate", navigate);
    window.addEventListener("tahiry-import", openImport);
    return () => { window.removeEventListener("tahiry-navigate", navigate); window.removeEventListener("tahiry-import", openImport); };
  }, []);

  function openSource(source: Passage) {
    setSelected(source);
    setPage("documents");
  }

  function openActivity() {
    setSelected(undefined);
    setPage("assistant");
    window.dispatchEvent(new Event("tahiry-activity"));
  }

  async function signOut() {
    setSigningOut(true);
    setSignOutError("");
    try {
      await onSignOut();
    } catch {
      setSignOutError("Impossible de fermer la session. Réessayez.");
      setSigningOut(false);
    }
  }

  return (
    <div className={`app-shell${sidebarCollapsed ? " sidebar-collapsed" : ""}`}>
      <aside className="sidebar">
        <div className="sidebar-header">
          <div className="brand" aria-label="Tahiry AI">
            <span className="brand-icon"><TahiryMark /></span>
            <span className="sidebar-brand-name"><strong>Tahiry AI</strong><small>Approvisionnement</small></span>
          </div>
          <button className="sidebar-toggle" type="button" aria-expanded={!sidebarCollapsed} aria-controls="workspace-nav"
            aria-label={sidebarCollapsed ? "Déplier la barre latérale" : "Replier la barre latérale"}
            title={sidebarCollapsed ? "Déplier la barre latérale" : "Replier la barre latérale"}
            onClick={() => setSidebarCollapsed(!sidebarCollapsed)}>
            {sidebarCollapsed ? <FaChevronRight aria-hidden="true" /> : <FaChevronLeft aria-hidden="true" />}
          </button>
        </div>
        <nav id="workspace-nav" aria-label="Navigation principale">
          <p className="sidebar-section-label" aria-hidden="true">Espace de travail</p>
          {navigation.map((item) => (
            <button type="button" key={item.id} aria-label={item.label} title={sidebarCollapsed ? item.label : undefined}
              aria-current={item.id === page ? "page" : undefined} onClick={() => {
                setSelected(undefined);
                setPage(item.id);
                window.scrollTo(0, 0);
              }}>
              <item.icon className="nav-icon" aria-hidden="true" /><span className="nav-label">{item.label}</span>
            </button>
          ))}
          <button type="button" className="sidebar-activity" aria-label="Activité de l’agent"
            title="Voir le parcours de la réponse" onClick={openActivity}>
            <FaChartLine className="nav-icon" aria-hidden="true" /><span className="nav-label">Activité</span>
          </button>
        </nav>
        <div className="sidebar-footer">
          <div className="account-menu">
            <button type="button" title="Se déconnecter" aria-label="Se déconnecter"
              disabled={signingOut} onClick={() => void signOut()}>
              <FaArrowRightFromBracket aria-hidden="true" /><span className="logout-label">Se déconnecter</span>
            </button>
          </div>
          {signOutError && <p className="account-error" role="alert">{signOutError}</p>}
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <span className="topbar-path">MadaTech Distribution <span className="breadcrumb" aria-hidden="true">/</span> <strong>{navigation.find((item) => item.id === page)?.label}</strong></span>
          <div className="topbar-end">
            <span className="workspace-mode">Données de démonstration</span>
            <button className="topbar-avatar" type="button" title="Se déconnecter" aria-label="Se déconnecter du profil"
              disabled={signingOut} onClick={() => void signOut()}>
              <FaUser aria-hidden="true" />
            </button>
          </div>
        </header>
        <div hidden={page !== "assistant"}><AssistantPage openSource={openSource} initialImportId={pendingImportId} /></div>
        {page === "inventory" && <InventoryPage />}
        {page === "documents" && <DocumentsPage selected={selected} onBackToAssistant={() => setPage("assistant")} />}
      </div>
    </div>
  );
}

export function App() {
  const [account, setAccount] = useState<Account | null>();
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    loadSession(controller.signal)
      .then(setAccount)
      .catch((cause) => {
        if (controller.signal.aborted) return;
        if (!(cause instanceof ApiError && cause.status === 401)) {
          setNotice("L’API est indisponible. Vérifiez que le backend est démarré.");
        }
        setAccount(null);
      });
    function expire() {
      setNotice("Votre session a expiré. Connectez-vous à nouveau.");
      setAccount(null);
    }
    sessionExpired.addEventListener("expired", expire);
    return () => {
      controller.abort();
      sessionExpired.removeEventListener("expired", expire);
    };
  }, []);

  if (account === undefined) return <p className="session-loading" role="status">Vérification de la session…</p>;
  if (account === null) return <LoginPage onLogin={setAccount} sessionNotice={notice} />;
  return <Workspace onSignOut={async () => {
    await logout();
    setNotice("Vous êtes déconnecté.");
    setAccount(null);
  }} />;
}
