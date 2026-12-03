import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  AlertCircle,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  AudioLines,
  BookOpen,
  Check,
  CheckCircle2,
  CircleHelp,
  Code2,
  Compass,
  Cpu,
  Database,
  Ellipsis,
  FileText,
  FolderOpen,
  Gauge,
  Hexagon,
  Layers3,
  LayoutDashboard,
  LifeBuoy,
  LoaderCircle,
  LogOut,
  Menu,
  MessageCircle,
  Network,
  Plus,
  Play,
  Radio,
  RotateCw,
  Search,
  Send,
  Settings,
  ShieldCheck,
  Sparkles,
  Square,
  WandSparkles,
  X,
  type LucideIcon,
} from "lucide-react";
import {
  ApiError,
  cancelMission,
  createConversation,
  executeMission,
  fetchAgents,
  fetchCurrentUser,
  fetchConversationMessages,
  fetchConversations,
  fetchMissions,
  fetchMissionMessages,
  fetchOrchestratorStatus,
  fetchUsageSummary,
  login,
  logout,
  planMission,
  register,
  sendConversationMessage,
} from "./lib/api";
import type { AgentIcon, AgentProfile } from "./types/agent";
import type { AuthenticatedUser } from "./types/auth";
import type {
  Mission,
  MissionMessage,
  OrchestratorStatus,
  Conversation,
  ConversationMessage,
  UsageSummary,
} from "./types/mission";

type Screen =
  | "Dashboard"
  | "Agent Universe"
  | "Mission Control"
  | "Agent Messenger"
  | "Creative Studio"
  | "Knowledge Vault"
  | "Settings";

const NAV_ITEMS: { label: Screen; icon: LucideIcon }[] = [
  { label: "Dashboard", icon: LayoutDashboard },
  { label: "Agent Universe", icon: Network },
  { label: "Mission Control", icon: Radio },
  { label: "Agent Messenger", icon: MessageCircle },
  { label: "Creative Studio", icon: WandSparkles },
  { label: "Knowledge Vault", icon: Database },
  { label: "Settings", icon: Settings },
];

const AGENT_ICONS: Record<AgentIcon, LucideIcon> = {
  network: Network,
  compass: Compass,
  sparkles: Sparkles,
  code: Code2,
  "book-open": BookOpen,
  "message-circle": MessageCircle,
  "chart-no-axes-combined": Gauge,
  "shield-check": ShieldCheck,
};

const AGENT_COLORS: Record<string, string> = {
  nexus: "violet",
  atlas: "blue",
  nova: "pink",
  cipher: "cyan",
  sage: "green",
  echo: "amber",
  oracle: "purple",
  sentinel: "red",
};

function App() {
  const [authLoading, setAuthLoading] = useState(true);
  const [authUser, setAuthUser] = useState<AuthenticatedUser | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);
  const [activeScreen, setActiveScreen] = useState<Screen>("Dashboard");
  const [agents, setAgents] = useState<AgentProfile[]>([]);
  const [loadingAgents, setLoadingAgents] = useState(true);
  const [apiError, setApiError] = useState<string | null>(null);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [missions, setMissions] = useState<Mission[]>([]);
  const [loadingMissions, setLoadingMissions] = useState(true);
  const [missionError, setMissionError] = useState<string | null>(null);
  const [orchestratorStatus, setOrchestratorStatus] = useState<OrchestratorStatus | null>(null);
  const [usageSummary, setUsageSummary] = useState<UsageSummary | null>(null);

  useEffect(() => {
    let active = true;
    void fetchCurrentUser()
      .then((session) => {
        if (active) setAuthUser(session.user);
      })
      .catch((error) => {
        if (!active) return;
        if (error instanceof ApiError && error.status === 401) {
          setAuthUser(null);
          return;
        }
        setAuthError(error instanceof Error ? error.message : "Could not check your session.");
      })
      .finally(() => {
        if (active) setAuthLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => {
      setAuthUser(null);
      setAuthError("Your session expired. Sign in again to continue.");
    };
    window.addEventListener("nexora:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("nexora:unauthorized", handleUnauthorized);
  }, []);

  const loadAgents = useCallback(async (signal?: AbortSignal) => {
    if (!authUser) return;
    setLoadingAgents(true);
    setApiError(null);
    try {
      const result = await fetchAgents(signal);
      setAgents(result.agents);
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setApiError(error instanceof Error ? error.message : "Unable to load agent profiles.");
    } finally {
      if (!signal?.aborted) setLoadingAgents(false);
    }
  }, [authUser]);

  useEffect(() => {
    if (!authUser) return;
    const controller = new AbortController();
    void loadAgents(controller.signal);
    return () => controller.abort();
  }, [authUser, loadAgents]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [activeScreen]);

  const refreshMissions = useCallback(async (silent = false) => {
    if (!authUser) return;
    if (!silent) setLoadingMissions(true);
    try {
      const result = await fetchMissions();
      setMissions(result.missions);
      setMissionError(null);
      void fetchUsageSummary().then(setUsageSummary).catch(() => setUsageSummary(null));
    } catch (error) {
      setMissionError(error instanceof Error ? error.message : "Unable to load missions.");
    } finally {
      if (!silent) setLoadingMissions(false);
    }
  }, [authUser]);

  useEffect(() => {
    if (!authUser) return;
    void fetchOrchestratorStatus()
      .then(setOrchestratorStatus)
      .catch(() => setOrchestratorStatus(null));
    void fetchUsageSummary()
      .then(setUsageSummary)
      .catch(() => setUsageSummary(null));
  }, [authUser]);

  useEffect(() => {
    if (!authUser) return;
    if (activeScreen === "Dashboard" || activeScreen === "Mission Control") {
      void refreshMissions();
    }
  }, [activeScreen, refreshMissions]);

  useEffect(() => {
    if (!missions.some((mission) => mission.status === "executing")) return;
    const timer = window.setInterval(() => void refreshMissions(true), 900);
    return () => window.clearInterval(timer);
  }, [missions, refreshMissions]);

  const navigate = (screen: Screen) => {
    setActiveScreen(screen);
    setMobileNavOpen(false);
    if (window.location.hash) {
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
    }
  };

  const handleLogout = async () => {
    setLoggingOut(true);
    setAuthError(null);
    try {
      await logout();
      setAuthUser(null);
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : "Could not sign out.");
    } finally {
      setLoggingOut(false);
    }
  };

  const handleAuthenticated = (user: AuthenticatedUser) => {
    setAuthError(null);
    setAuthUser(user);
  };

  if (authLoading) {
    return <div className="auth-loading"><LoaderCircle size={20} className="spin-icon" />Checking secure session…</div>;
  }
  if (!authUser) {
    return (
      <AuthScreen
        initialError={authError}
        onAuthenticated={handleAuthenticated}
      />
    );
  }

  return (
    <div className="app-shell">
      {mobileNavOpen && (
        <button
          className="mobile-backdrop"
          aria-label="Close navigation"
          onClick={() => setMobileNavOpen(false)}
        />
      )}
      <Sidebar
        activeScreen={activeScreen}
        onNavigate={navigate}
        agentCount={agents.length}
        providerStatus={orchestratorStatus?.provider_status ?? "provider_not_configured"}
        mobileOpen={mobileNavOpen}
        onClose={() => setMobileNavOpen(false)}
      />
      <main className="main-shell">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="icon-button mobile-menu"
              aria-label="Open navigation"
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu size={19} />
            </button>
            <div className="breadcrumb">
              <span>Workspace</span>
              <span className="breadcrumb-divider">/</span>
              <strong>{activeScreen}</strong>
            </div>
          </div>
          <div className="topbar-actions">
            <span className="system-status"><span className="preview-dot" /> Signed in</span>
            <div className="user-menu">
              <div className="user-avatar">{authUser.email.slice(0, 1).toUpperCase()}</div>
              <div className="user-meta"><strong>{authUser.email}</strong><span>Personal account</span></div>
              <button
                className="icon-button logout-button"
                aria-label="Sign out"
                title="Sign out"
                disabled={loggingOut}
                onClick={() => void handleLogout()}
              >
                {loggingOut ? <LoaderCircle size={15} className="spin-icon" /> : <LogOut size={15} />}
              </button>
            </div>
          </div>
        </header>

        <div className="page-scroll">
          {apiError && (
            <div className="api-alert" role="alert">
              <div><Radio size={16} /><span>{apiError}</span></div>
              <button onClick={() => void loadAgents()} disabled={loadingAgents}>
                {loadingAgents ? "Connecting…" : "Retry connection"}
              </button>
            </div>
          )}
          <AnimatePresence mode="wait">
            <motion.div
              key={activeScreen}
              className="page-content"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2 }}
            >
              {activeScreen === "Dashboard" && (
                <Dashboard agents={agents} loading={loadingAgents} missions={missions} loadingMissions={loadingMissions} providerStatus={orchestratorStatus?.provider_status ?? "provider_not_configured"} onNavigate={navigate} />
              )}
              {activeScreen === "Agent Universe" && (
                <AgentUniverse agents={agents} loading={loadingAgents} />
              )}
              {activeScreen === "Mission Control" && (
                <MissionControl
                  agents={agents}
                  missions={missions}
                  loading={loadingMissions}
                  error={missionError}
                  providerStatus={orchestratorStatus?.provider_status ?? "provider_not_configured"}
                  providerMessage={orchestratorStatus?.provider_message ?? "Checking provider configuration."}
                  onRefresh={refreshMissions}
                />
              )}
              {activeScreen === "Agent Messenger" && <AgentMessenger agents={agents} providerStatus={orchestratorStatus?.provider_status ?? "provider_not_configured"} />}
              {activeScreen === "Creative Studio" && (
                <CreativeStudio providerStatus={orchestratorStatus?.provider_status ?? "provider_not_configured"} />
              )}
              {activeScreen === "Knowledge Vault" && <KnowledgeVault />}
              {activeScreen === "Settings" && (
                <SettingsScreen authEmail={authUser.email} apiError={apiError} apiLoading={loadingAgents} status={orchestratorStatus} usage={usageSummary} onRetry={() => void loadAgents()} />
              )}
            </motion.div>
          </AnimatePresence>
          <footer className="page-footer">
            <span>© {new Date().getFullYear()} NEXORA AI</span>
            <span>One Intelligence. Many Minds. Infinite Possibilities.</span>
          </footer>
        </div>
      </main>
    </div>
  );
}

function AuthScreen({
  initialError,
  onAuthenticated,
}: {
  initialError: string | null;
  onAuthenticated: (user: AuthenticatedUser) => void;
}) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(initialError);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const session = mode === "register"
        ? await register(email, password)
        : await login(email, password);
      setPassword("");
      onAuthenticated(session.user);
    } catch (authError) {
      setError(
        authError instanceof ApiError
          ? authError.message
          : authError instanceof Error
            ? authError.message
            : "Authentication failed. Try again.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="auth-title">
        <div className="auth-brand-mark"><Hexagon size={24} /><span /></div>
        <p className="eyebrow">ONE INTELLIGENCE. MANY MINDS.</p>
        <h1 id="auth-title">{mode === "login" ? "Welcome back." : "Create your account."}</h1>
        <p className="auth-copy">
          Sign in to your private NEXORA workspace. Your missions and conversations are scoped to your account.
        </p>
        {error && <div className="mission-alert" role="alert"><AlertCircle size={16} />{error}</div>}
        <form className="auth-form" onSubmit={(event) => void handleSubmit(event)}>
          <label htmlFor="auth-email">Email address</label>
          <input
            id="auth-email"
            type="email"
            autoComplete="email"
            required
            maxLength={254}
            value={email}
            disabled={submitting}
            onChange={(event) => setEmail(event.target.value)}
          />
          <label htmlFor="auth-password">Password</label>
          <input
            id="auth-password"
            type="password"
            autoComplete={mode === "register" ? "new-password" : "current-password"}
            required
            minLength={mode === "register" ? 12 : 1}
            maxLength={128}
            value={password}
            disabled={submitting}
            onChange={(event) => setPassword(event.target.value)}
          />
          {mode === "register" && (
            <small className="auth-hint">Use at least 12 characters. Passwords are protected with Argon2id.</small>
          )}
          <button className="button button-primary auth-submit" type="submit" disabled={submitting}>
            {submitting && <LoaderCircle size={15} className="spin-icon" />}
            {submitting ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}
          </button>
        </form>
        <p className="auth-switch">
          {mode === "login" ? "New to NEXORA?" : "Already have an account?"}
          <button
            type="button"
            disabled={submitting}
            onClick={() => {
              setMode((current) => current === "login" ? "register" : "login");
              setError(null);
            }}
          >
            {mode === "login" ? "Create an account" : "Sign in"}
          </button>
        </p>
      </section>
    </main>
  );
}

function Sidebar({
  activeScreen,
  onNavigate,
  agentCount,
  providerStatus,
  mobileOpen,
  onClose,
}: {
  activeScreen: Screen;
  onNavigate: (screen: Screen) => void;
  agentCount: number;
  providerStatus: OrchestratorStatus["provider_status"];
  mobileOpen: boolean;
  onClose: () => void;
}) {
  return (
    <aside className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}>
      <div className="brand-row">
        <div className="brand-mark"><Hexagon size={24} strokeWidth={1.7} /><span /></div>
        <div className="brand-copy"><strong>NEXORA<span>AI</span></strong><small>INTELLIGENCE, IN ORBIT</small></div>
        <button className="icon-button sidebar-close" aria-label="Close navigation" onClick={onClose}><X size={18} /></button>
      </div>

      <div className="workspace-switcher">
        <div className="workspace-symbol"><Layers3 size={16} /></div>
        <span><strong>Personal workspace</strong><small>Foundation preview</small></span>
      </div>

      <div className="nav-label">WORKSPACE</div>
      <nav className="primary-nav" aria-label="Main navigation">
        {NAV_ITEMS.map(({ label, icon: Icon }) => (
          <button
            key={label}
            className={`nav-item ${activeScreen === label ? "nav-item-active" : ""}`}
            onClick={() => onNavigate(label)}
            aria-current={activeScreen === label ? "page" : undefined}
          >
            <Icon size={17} strokeWidth={1.8} /><span>{label}</span>
            {label === "Agent Universe" && <span className="nav-count">{agentCount}</span>}
          </button>
        ))}
      </nav>

      <div className="sidebar-bottom">
        <div className="credits-card">
          <div className="credits-head"><span className="credits-icon"><Cpu size={15} /></span><span>Foundation status</span></div>
          <div className="credits-value">Preview <small>build</small></div>
          <div className="credits-note">AI provider <span>{providerStatus === "configured" ? "Configured" : "Not configured"}</span></div>
        </div>
        <div className="help-link"><CircleHelp size={16} /> Foundation preview</div>
        <div className="sidebar-version"><span className="version-pill">BETA</span> v0.3.0 <span className="version-spacer" /> AI foundation</div>
      </div>
    </aside>
  );
}

function PageHeading({
  eyebrow,
  title,
  subtitle,
  action,
}: {
  eyebrow: string;
  title: ReactNode;
  subtitle: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{subtitle}</p></div>
      {action}
    </div>
  );
}

function Dashboard({
  agents,
  loading,
  missions,
  loadingMissions,
  providerStatus,
  onNavigate,
}: {
  agents: AgentProfile[];
  loading: boolean;
  missions: Mission[];
  loadingMissions: boolean;
  providerStatus: OrchestratorStatus["provider_status"];
  onNavigate: (screen: Screen) => void;
}) {
  return (
    <>
      <PageHeading
        eyebrow={new Intl.DateTimeFormat("en", { weekday: "long", month: "long", day: "2-digit", year: "numeric" }).format(new Date()).toUpperCase()}
        title={<>Your intelligence, <span className="text-gradient">in orbit.</span></>}
        subtitle="Welcome to your command center. Your AI workspace is ready when you are."
        action={<button className="button button-primary" onClick={() => onNavigate("Mission Control")}><Plus size={16} /> New mission</button>}
      />

      <section className="hero-panel">
        <div className="hero-grid" />
        <div className="hero-orbit orbit-one" /><div className="hero-orbit orbit-two" />
        <div className="hero-copy">
          <div className="hero-kicker"><span className="kicker-line" /> CENTRAL INTELLIGENCE <span className="hero-live">FOUNDATION</span></div>
          <h2>One mind.<br /><span>Infinite reach.</span></h2>
          <p>Your workspace for orchestrating human ambition with a universe of specialized intelligence.</p>
          <button className="button button-hero" onClick={() => onNavigate("Agent Universe")}>Explore your agents <ArrowRight size={15} /></button>
        </div>
        <div className="hero-graphic" aria-hidden="true">
          <div className="graphic-ring ring-outer" /><div className="graphic-ring ring-middle" /><div className="graphic-ring ring-inner" />
          <div className="graphic-center"><Hexagon size={46} strokeWidth={1.2} /><Sparkles size={17} /></div>
          <div className="orbit-node node-top"><Compass size={14} /></div>
          <div className="orbit-node node-right"><Code2 size={14} /></div>
          <div className="orbit-node node-bottom"><BookOpen size={14} /></div>
          <div className="orbit-node node-left"><Activity size={14} /></div>
          <div className="orbit-caption">NEXUS <span>·</span> CORE</div>
        </div>
        <div className="hero-foot"><span>Persistent missions and conversations</span><span>Model provider <strong>{providerStatus === "configured" ? "configured" : "not configured"}</strong></span></div>
      </section>

      <div className="stats-grid">
        <StatCard label="Configured agents" value={loading ? "—" : String(agents.length).padStart(2, "0")} icon={Network} detail="Profiles configured" color="violet" />
        <StatCard label="Missions completed" value={loadingMissions ? "—" : String(missions.filter((mission) => mission.status === "completed").length)} icon={Check} detail={loadingMissions ? "Loading mission history" : "Recorded by the mission API"} color="blue" />
        <StatCard label="Knowledge items" value="—" icon={Database} detail="No knowledge source connected" color="cyan" />
        <StatCard label="Active workflows" value={loadingMissions ? "—" : String(missions.filter((mission) => mission.status === "executing").length)} icon={Activity} detail="Current execution status" color="pink" />
      </div>

      <div className="dashboard-columns">
        <section className="panel agents-panel">
          <div className="panel-heading"><div><h3>Agent universe</h3><p>Your specialized intelligence profiles</p></div><button className="text-link" onClick={() => onNavigate("Agent Universe")}>View all <ArrowRight size={14} /></button></div>
          {loading ? <LoadingLine label="Loading agent profiles…" /> : agents.length ? (
            <div className="agent-list">
              {agents.slice(0, 4).map((agent) => <AgentRow key={agent.id} agent={agent} />)}
            </div>
          ) : <EmptyState icon={Network} title="Agent profiles unavailable" detail="Connect to the backend to load configured profiles." />}
          <button className="panel-bottom-link" onClick={() => onNavigate("Agent Universe")}><Plus size={15} /> Explore all profiles</button>
        </section>

        <section className="panel missions-panel">
          <div className="panel-heading"><div><h3>Recent missions</h3><p>Your activity at a glance</p></div><Ellipsis size={18} className="muted-icon" aria-hidden="true" /></div>
          {missions.length ? (
            <div className="dashboard-mission-list">
              {missions.slice(0, 3).map((mission) => (
                <button key={mission.id} className="dashboard-mission-row" onClick={() => onNavigate("Mission Control")}>
                  <span className="mission-row-icon"><Radio size={14} /></span>
                  <span className="dashboard-mission-copy"><strong>{mission.goal}</strong><small>{mission.subtasks.length} planned task{mission.subtasks.length === 1 ? "" : "s"} · {formatDate(mission.created_at)}</small></span>
                  <MissionStatusBadge status={mission.status} />
                </button>
              ))}
            </div>
          ) : <EmptyState icon={Radio} title="Your mission log is clear" detail="Create a mission to see its plan and execution status here." />}
          <button className="panel-bottom-link" onClick={() => onNavigate("Mission Control")}><Plus size={15} /> Configure a mission</button>
        </section>
      </div>

      <div className="dashboard-columns lower-columns">
        <section className="panel activity-panel">
          <div className="panel-heading"><div><h3>Activity feed</h3><p>Workspace events</p></div><span className="feed-filter">Preview</span></div>
          <EmptyState icon={Activity} title="Nothing happening just yet" detail="System and agent activity will show up here." compact />
        </section>
        <section className="panel quick-panel">
          <div className="panel-heading"><div><h3>Quick actions</h3><p>Jump back into your workflow</p></div></div>
          <div className="quick-actions">
            <QuickAction icon={Radio} title="Plan a mission" detail="Mission Control" color="violet" onClick={() => onNavigate("Mission Control")} />
            <QuickAction icon={MessageCircle} title="Open messenger" detail="Agent Messenger" color="blue" onClick={() => onNavigate("Agent Messenger")} />
            <QuickAction icon={WandSparkles} title="Create something" detail="Creative Studio" color="pink" onClick={() => onNavigate("Creative Studio")} />
            <QuickAction icon={FolderOpen} title="Browse knowledge" detail="Knowledge Vault" color="cyan" onClick={() => onNavigate("Knowledge Vault")} />
          </div>
        </section>
      </div>
    </>
  );
}

function StatCard({ label, value, icon: Icon, detail, color }: { label: string; value: string; icon: LucideIcon; detail: string; color: string }) {
  return <div className="stat-card"><div className="stat-top"><span>{label}</span><span className={`stat-icon ${color}`}><Icon size={16} /></span></div><div className="stat-value">{value}</div><div className="stat-detail">{detail}</div></div>;
}

function AgentUniverse({ agents, loading }: { agents: AgentProfile[]; loading: boolean }) {
  const [search, setSearch] = useState("");
  const filteredAgents = agents.filter((agent) =>
    `${agent.name} ${agent.role} ${agent.description} ${agent.capabilities.join(" ")}`.toLowerCase().includes(search.toLowerCase()),
  );
  return (
    <>
      <PageHeading eyebrow="THE COLLECTIVE" title={<>Agent <span className="text-gradient">universe.</span></>} subtitle="Role-specific profiles routed through Nexus and the configured backend model provider." action={<span className="count-chip"><span className="status-dot" /> {loading ? "…" : `${agents.length} profiles`}</span>} />
      <div className="universe-banner"><div className="universe-banner-icon"><Network size={20} /></div><div><strong>Meet your intelligence layer</strong><p>Specialist roles share one bounded backend execution service; they are not independent processes or separate models.</p></div><div className="banner-orbit"><div /><div /><div /></div></div>
      <div className="section-toolbar"><div><h2>All profiles <span>{loading ? "…" : agents.length.toString().padStart(2, "0")}</span></h2><p>Specialists routed by mission capability</p></div><label className="search-field"><Search size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search profiles..." aria-label="Search profiles" /></label></div>
      {loading ? <LoadingLine label="Loading configured profiles…" /> : filteredAgents.length ? (
        <div className="agent-grid">
          {filteredAgents.map((agent, index) => <AgentCard key={agent.id} agent={agent} index={index} />)}
        </div>
      ) : <EmptyState icon={Network} title={agents.length ? "No matching profiles" : "No profiles available"} detail={agents.length ? "Try another name or capability." : "Check the API connection and try again."} />}
    </>
  );
}

function AgentRow({ agent }: { agent: AgentProfile }) {
  return <div className="agent-row"><AgentAvatar agent={agent} /><div className="agent-row-copy"><strong>{agent.name}</strong><span>{agent.role}</span></div><span className="configured-badge"><span /> Configured</span></div>;
}

function AgentCard({ agent, index }: { agent: AgentProfile; index: number }) {
  const Icon = AGENT_ICONS[agent.icon];
  return (
    <motion.article className="agent-card" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.045 }}>
      <div className="agent-card-top"><AgentAvatar agent={agent} large /><span className="configured-badge"><span /> Configured</span></div>
      <h3>{agent.name}</h3><div className="agent-role">{agent.role}</div><p>{agent.description}</p>
      <div className="capability-list">{agent.capabilities.map((capability) => <span key={capability}>{capability}</span>)}</div>
      <div className="agent-card-foot"><span><Icon size={13} /> Shared execution</span><ArrowUpRight size={15} /></div>
    </motion.article>
  );
}

function AgentAvatar({ agent, large = false }: { agent: AgentProfile; large?: boolean }) {
  const Icon = AGENT_ICONS[agent.icon];
  return <div className={`agent-avatar ${AGENT_COLORS[agent.id] ?? "violet"} ${large ? "agent-avatar-large" : ""}`}><Icon size={large ? 22 : 17} strokeWidth={1.7} /></div>;
}

function MissionControl({
  agents,
  missions,
  loading,
  error,
  providerStatus,
  providerMessage,
  onRefresh,
}: {
  agents: AgentProfile[];
  missions: Mission[];
  loading: boolean;
  error: string | null;
  providerStatus: OrchestratorStatus["provider_status"];
  providerMessage: string;
  onRefresh: (silent?: boolean) => Promise<void>;
}) {
  const [goal, setGoal] = useState("");
  const [councilAgentIds, setCouncilAgentIds] = useState<string[]>([]);
  const [selectedMissionId, setSelectedMissionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<MissionMessage[]>([]);
  const [messagesError, setMessagesError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const selectedMission =
    missions.find((mission) => mission.id === selectedMissionId) ?? missions[0] ?? null;

  const toggleCouncilAgent = (agentId: string) => {
    setCouncilAgentIds((current) =>
      current.includes(agentId)
        ? current.filter((id) => id !== agentId)
        : current.length < 4
          ? [...current, agentId]
          : current,
    );
  };

  useEffect(() => {
    if (!selectedMission) {
      setMessages([]);
      return;
    }
    const controller = new AbortController();
    const loadMessages = async () => {
      try {
        const response = await fetchMissionMessages(selectedMission.id, controller.signal);
        setMessages(response.messages);
        setMessagesError(null);
      } catch (loadError) {
        if (loadError instanceof DOMException && loadError.name === "AbortError") return;
        setMessagesError(loadError instanceof Error ? loadError.message : "Unable to load activity.");
      }
    };
    void loadMessages();
    const timer =
      selectedMission.status === "executing"
        ? window.setInterval(() => void loadMessages(), 900)
        : undefined;
    return () => {
      controller.abort();
      if (timer !== undefined) window.clearInterval(timer);
    };
  }, [selectedMission?.id, selectedMission?.status]);

  const handlePlan = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (goal.trim().length < 8 || councilAgentIds.length === 1) return;
    setSubmitting(true);
    setActionError(null);
    try {
      const mission = await planMission(goal.trim(), councilAgentIds);
      setSelectedMissionId(mission.id);
      setGoal("");
      setCouncilAgentIds([]);
      await onRefresh();
    } catch (planError) {
      setActionError(planError instanceof Error ? planError.message : "Could not plan this mission.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleExecution = async (mission: Mission) => {
    setSubmitting(true);
    setActionError(null);
    try {
      await executeMission(mission.id);
      await onRefresh(true);
    } catch (executionError) {
      setActionError(executionError instanceof Error ? executionError.message : "Could not start execution.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async (mission: Mission) => {
    setSubmitting(true);
    setActionError(null);
    try {
      await cancelMission(mission.id);
      await onRefresh(true);
    } catch (cancelError) {
      setActionError(cancelError instanceof Error ? cancelError.message : "Could not cancel this mission.");
    } finally {
      setSubmitting(false);
    }
  };

  const agentNames = new Map(agents.map((agent) => [agent.id, agent.name]));
  return (
    <>
      <PageHeading
        eyebrow="WORKFLOW ORCHESTRATION"
        title={<>Mission <span className="text-gradient">control.</span></>}
        subtitle="Nexus creates a bounded plan, delegates model-backed specialist work, and synthesizes the returned results."
        action={<span className={`connection-pill ${providerStatus !== "configured" ? "provider-unavailable" : ""}`}><span />{providerStatus === "configured" ? "Model provider configured" : "AI provider unavailable"}</span>}
      />
      {error && <div className="mission-alert" role="alert"><AlertCircle size={16} />{error}</div>}
      {actionError && <div className="mission-alert" role="alert"><AlertCircle size={16} />{actionError}</div>}
      <section className="mission-workspace panel">
        <div className="mission-workspace-head"><div className="mission-step"><span>01</span> MISSION BRIEF</div><span className="draft-label">NEXUS PLANNER</span></div>
        <h2>What would you like to accomplish?</h2>
        <p>{providerMessage} Rule-based planning remains available, but mission execution requires a working model provider and will not substitute fabricated results.</p>
        <form onSubmit={handlePlan}>
          <textarea
            value={goal}
            onChange={(event) => setGoal(event.target.value)}
            minLength={8}
            maxLength={4000}
            required
            placeholder="Describe a learning goal, coding task, research request, or other outcome…"
            aria-label="Mission goal"
          />
          <fieldset className="council-selection" disabled={submitting}>
            <legend>Optional specialist council</legend>
            <p>Choose none for automatic routing, or select 2–4 specialists for sequential context-sharing and Nexus synthesis.</p>
            <div className="council-options">
              {agents.filter((agent) => agent.id !== "nexus").map((agent) => (
                <label className={`council-option ${councilAgentIds.includes(agent.id) ? "council-option-selected" : ""}`} key={agent.id}>
                  <input
                    type="checkbox"
                    checked={councilAgentIds.includes(agent.id)}
                    disabled={!councilAgentIds.includes(agent.id) && councilAgentIds.length >= 4}
                    onChange={() => toggleCouncilAgent(agent.id)}
                  />
                  <AgentAvatar agent={agent} />
                  <span><strong>{agent.name}</strong><small>{agent.role}</small></span>
                </label>
              ))}
            </div>
            <small className="council-selection-hint" aria-live="polite">
              {councilAgentIds.length === 1
                ? "Select at least one more specialist, or clear this selection for automatic routing."
                : councilAgentIds.length > 1
                  ? `${councilAgentIds.length} specialists selected. Each receives prior completed results in order.`
                  : "No specialists selected; Nexus will choose based on the request."}
            </small>
          </fieldset>
          <div className="mission-form-foot">
            <span><ShieldCheck size={14} /> Goal is sent to your local NEXORA backend.</span>
            <button className="button button-primary" type="submit" disabled={submitting || goal.trim().length < 8 || councilAgentIds.length === 1}>
              {submitting ? <LoaderCircle size={15} className="spin-icon" /> : <Plus size={16} />}
              {submitting ? "Working…" : "Plan mission"}
            </button>
          </div>
        </form>
      </section>

      <div className="mission-workbench">
        <section className="panel mission-history">
          <div className="panel-heading"><div><h3>Mission history</h3><p>{loading ? "Refreshing…" : `${missions.length} planned mission${missions.length === 1 ? "" : "s"}`}</p></div><button className="icon-button" aria-label="Refresh missions" onClick={() => void onRefresh()}><RotateCw size={15} /></button></div>
          {missions.length ? missions.map((mission) => (
            <button
              key={mission.id}
              className={`mission-history-row ${selectedMission?.id === mission.id ? "mission-history-selected" : ""}`}
              onClick={() => setSelectedMissionId(mission.id)}
            >
              <span className="mission-history-icon"><Radio size={14} /></span>
              <span className="mission-history-copy"><strong>{mission.goal}</strong><small>{mission.subtasks.length} task{mission.subtasks.length === 1 ? "" : "s"} · {formatDate(mission.created_at)}</small></span>
              <MissionStatusBadge status={mission.status} />
            </button>
          )) : <EmptyState icon={Radio} title={loading ? "Loading missions" : "No missions yet"} detail={loading ? "Fetching mission history from the backend." : "Submit a goal above to generate your first execution plan."} />}
        </section>

        <div className="mission-details-column">
          {selectedMission ? (
            <>
              <section className="panel mission-detail-panel">
                <div className="mission-detail-title">
                  <div><div className="eyebrow">MISSION PLAN · {selectedMission.intent.complexity.toUpperCase()} COMPLEXITY</div><h2>{selectedMission.goal}</h2></div>
                  <MissionStatusBadge status={selectedMission.status} />
                </div>
                <div className="mission-intent"><span>Category</span><strong>{selectedMission.intent.category.replace("_", " ")}</strong><span>Planning</span><strong>{selectedMission.planning_mode === "provider" ? "Model-classified" : "Local rules · provider unavailable"}</strong><span>Requirements</span><strong>{selectedMission.requirements.join(" · ")}</strong></div>
                <div className="selected-agent-list">
                  <div className="subsection-title">Selected specialists <span>{selectedMission.selected_agents.length}</span></div>
                  <div className="selected-agent-chips">{selectedMission.selected_agents.map((id) => {
                    const agent = agents.find((item) => item.id === id);
                    return <span className="selected-agent-chip" key={id}>{agent ? <AgentAvatar agent={agent} /> : null}<strong>{agentNames.get(id) ?? id}</strong></span>;
                  })}</div>
                </div>
                <div className="subtask-section">
                  <div className="subsection-title">Execution plan <span>{selectedMission.subtasks.filter((task) => task.status === "completed").length}/{selectedMission.subtasks.length} complete</span></div>
                  {selectedMission.subtasks.length > 0 && (
                    <div className="mission-progress" role="progressbar" aria-valuenow={selectedMission.progress} aria-valuemin={0} aria-valuemax={100} aria-label="Mission progress">
                      <span style={{ width: `${selectedMission.progress}%` }} />
                    </div>
                  )}
                  <div className="subtask-list">
                    {selectedMission.subtasks.map((task, index) => (
                      <div className="subtask-row" key={task.id}>
                        <div className={`subtask-step subtask-${task.status}`}>{task.status === "completed" ? <CheckCircle2 size={15} /> : task.status === "running" ? <LoaderCircle size={15} className="spin-icon" /> : <span>{String(index + 1).padStart(2, "0")}</span>}</div>
                        <div className="subtask-copy"><strong>{task.title}</strong><p>{task.description}</p><small>Assigned to {agentNames.get(task.agent_id) ?? task.agent_id}{task.dependencies.length ? ` · Depends on ${task.dependencies.join(", ")}` : " · No dependencies"}</small>
                          {task.result && <div className="task-result task-result-provider"><span>MODEL-GENERATED · NOT INDEPENDENTLY VERIFIED</span><p>{task.result.content}</p>{task.result.assumptions.length > 0 && <small>Assumptions: {task.result.assumptions.join(" · ")}</small>}{task.result.caveats.length > 0 && <small>Caveats: {task.result.caveats.join(" · ")}</small>}</div>}
                          {task.error && <div className="task-error"><AlertCircle size={13} />{task.error}</div>}
                        </div>
                        <span className={`subtask-status subtask-status-${task.status}`}>{task.status.replace("_", " ")}</span>
                      </div>
                    ))}
                  </div>
                </div>
                {selectedMission.result && (
                  <div className="mission-result-summary">
                    <strong>{selectedMission.status === "failed" ? "Partial results · mission failed" : "Mission response · model-generated"}</strong>
                    <p>{selectedMission.result.summary}</p>
                    <span>Provider status: {selectedMission.result.provider_status.replace(/_/g, " ")}</span>
                  </div>
                )}
                {selectedMission.errors.map((missionIssue) => <div className="task-error" key={missionIssue}><AlertCircle size={13} />{missionIssue}</div>)}
                <div className="mission-action-row">
                  {selectedMission.status === "pending" && <button className="button button-primary" onClick={() => void handleExecution(selectedMission)} disabled={submitting}><Play size={14} /> Execute plan</button>}
                  {selectedMission.status === "executing" && <button className="button button-danger" onClick={() => void handleCancel(selectedMission)} disabled={submitting}><Square size={13} /> Cancel mission</button>}
                  {selectedMission.status === "failed" && <span className="mission-action-note">This plan failed. Create a new mission to retry.</span>}
                  {selectedMission.status === "cancelled" && <span className="mission-action-note">Mission cancelled. No pending tasks will continue.</span>}
                </div>
              </section>
              <section className="panel mission-activity-panel">
                <div className="panel-heading"><div><h3>Agent activity</h3><p>Messages exchanged through the shared execution service</p></div><span className="feed-filter">{messages.length} events</span></div>
                {messagesError ? <div className="mission-inline-error">{messagesError}</div> : messages.length ? (
                  <div className="mission-message-list">
                    {messages.slice(-8).reverse().map((message) => <MissionMessageRow key={message.id} message={message} agentNames={agentNames} />)}
                  </div>
                ) : <EmptyState icon={MessageCircle} title="No agent activity yet" detail="Assignments and results appear when you execute a mission." compact />}
              </section>
            </>
          ) : (
            <section className="panel mission-no-selection"><EmptyState icon={Radio} title="No plan selected" detail="Plan a goal to inspect the selected agents, dependency graph, and execution activity." /></section>
          )}
        </div>
      </div>
      <div className="info-strip"><div className="info-icon"><Cpu size={17} /></div><div><strong>Context-sharing collaboration</strong><p>Specialists use the shared bounded backend service, not independent processes. In a council, each specialist receives completed prior outputs; Nexus records the handoffs and synthesizes the final response.</p></div></div>
    </>
  );
}

function MissionStatusBadge({ status }: { status: Mission["status"] }) {
  return <span className={`mission-status-badge mission-status-${status}`}><span />{status.replace("_", " ")}</span>;
}

function MissionMessageRow({
  message,
  agentNames,
}: {
  message: MissionMessage;
  agentNames: Map<string, string>;
}) {
  return (
    <div className="mission-message-row">
      <span className="message-type-icon"><MessageCircle size={13} /></span>
      <div><strong>{agentNames.get(message.sender_agent) ?? "Nexus"} <span>→</span> {agentNames.get(message.recipient_agent) ?? "Nexus"}</strong><small>{message.message_type.replace(/_/g, " ")} · {formatDate(message.timestamp)}</small><p>{message.content}</p></div>
    </div>
  );
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }).format(new Date(value));
}

function AgentMessenger({
  agents,
  providerStatus,
}: {
  agents: AgentProfile[];
  providerStatus: OrchestratorStatus["provider_status"];
}) {
  const [selectedAgentId, setSelectedAgentId] = useState("nexus");
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [loadingConversations, setLoadingConversations] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const currentAgent = agents.find((agent) => agent.id === selectedAgentId);
  const activeConversation = conversations.find((item) => item.id === conversationId);
  const hasPendingMessage = messages.some((message) => message.status === "pending");

  const loadConversations = useCallback(async (signal?: AbortSignal) => {
    try {
      const response = await fetchConversations(signal);
      setConversations(response.conversations);
      setConversationId((current) =>
        current && response.conversations.some((item) => item.id === current)
          ? current
          : response.conversations[0]?.id ?? null,
      );
      setError(null);
    } catch (loadError) {
      if (loadError instanceof DOMException && loadError.name === "AbortError") return;
      setError(loadError instanceof Error ? loadError.message : "Unable to load conversations.");
    } finally {
      if (!signal?.aborted) setLoadingConversations(false);
    }
  }, []);

  const loadMessages = useCallback(async (signal?: AbortSignal) => {
    if (!conversationId) {
      setMessages([]);
      return;
    }
    setLoadingMessages(true);
    try {
      const response = await fetchConversationMessages(conversationId, signal);
      setMessages(response.messages);
      setError(null);
    } catch (loadError) {
      if (loadError instanceof DOMException && loadError.name === "AbortError") return;
      setError(loadError instanceof Error ? loadError.message : "Unable to load conversation messages.");
    } finally {
      if (!signal?.aborted) setLoadingMessages(false);
    }
  }, [conversationId]);

  useEffect(() => {
    const controller = new AbortController();
    void loadConversations(controller.signal);
    return () => controller.abort();
  }, [loadConversations]);

  useEffect(() => {
    const controller = new AbortController();
    void loadMessages(controller.signal);
    if (!hasPendingMessage) return () => controller.abort();
    const timer = window.setInterval(() => void loadMessages(controller.signal), 1200);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [conversationId, hasPendingMessage, loadMessages]);

  const handleNewConversation = async () => {
    setError(null);
    try {
      const conversation = await createConversation();
      setConversations((existing) => [conversation, ...existing]);
      setConversationId(conversation.id);
      setMessages([]);
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : "Unable to start a conversation.");
    }
  };

  const handleSend = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const content = draft.trim();
    if (!content || sending) return;
    setSending(true);
    setError(null);
    try {
      let activeId = conversationId;
      if (!activeId) {
        const conversation = await createConversation();
        setConversations((existing) => [conversation, ...existing]);
        setConversationId(conversation.id);
        activeId = conversation.id;
      }
      await sendConversationMessage(activeId, content, selectedAgentId);
      setDraft("");
      const [messageResponse, conversationResponse] = await Promise.all([
        fetchConversationMessages(activeId),
        fetchConversations(),
      ]);
      setMessages(messageResponse.messages);
      setConversations(conversationResponse.conversations);
    } catch (sendError) {
      setError(sendError instanceof Error ? sendError.message : "Unable to send this message.");
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <PageHeading eyebrow="PERSISTENT CONVERSATIONS" title={<>Agent <span className="text-gradient">messenger.</span></>} subtitle="Continue conversations with Nexus or route a turn to a specialist. Responses are generated by your configured backend model provider." />
      {providerStatus !== "configured" && <div className="mission-alert" role="status"><AlertCircle size={16} />No model provider is configured. Conversations can be stored, but requests will fail explicitly until a provider is configured on the backend.</div>}
      {error && <div className="mission-alert" role="alert"><AlertCircle size={16} />{error}</div>}
      <div className="messenger-layout">
        <section className="panel messenger-roster"><div className="panel-heading"><div><h3>Profiles</h3><p>{agents.length} configured</p></div><Search size={16} className="muted-icon" /></div>
          {agents.map((agent) => <button key={agent.id} className={`roster-item ${selectedAgentId === agent.id ? "roster-selected" : ""}`} onClick={() => setSelectedAgentId(agent.id)}><AgentAvatar agent={agent} /><span><strong>{agent.name}</strong><small>{agent.role}</small></span></button>)}
          <div className="conversation-list-head"><strong>Conversations</strong><button className="icon-button" onClick={() => void handleNewConversation()} aria-label="Start new conversation"><Plus size={15} /></button></div>
          {loadingConversations ? <LoadingLine label="Loading conversations…" /> : conversations.map((conversation) => <button key={conversation.id} className={`conversation-list-item ${conversationId === conversation.id ? "roster-selected" : ""}`} onClick={() => setConversationId(conversation.id)}><strong>{conversation.title}</strong><small>{conversation.message_count} messages · {formatDate(conversation.updated_at)}</small></button>)}
          {!loadingConversations && conversations.length === 0 && <p className="conversation-list-empty">No saved conversations yet.</p>}
        </section>
        <section className="panel conversation-panel">
          {currentAgent ? <><div className="conversation-head"><AgentAvatar agent={currentAgent} /><div><strong>{currentAgent.name}</strong><span>{currentAgent.role} <i /> {providerStatus === "configured" ? "Provider configured" : "Provider unavailable"}</span></div><Ellipsis size={18} className="muted-icon" aria-hidden="true" /></div>
          {activeConversation && <div className="active-conversation-title"><strong>{activeConversation.title}</strong><span>Messages are stored privately for your account.</span></div>}
          <div className="conversation-messages" aria-live="polite">
            {loadingMessages && messages.length === 0 ? <LoadingLine label="Loading message history…" /> : messages.length ? messages.map((message) => {
              const respondingAgent = agents.find((agent) => agent.id === message.agent_id);
              return <article className={`chat-message chat-message-${message.role}`} key={message.id}>
                <div className="chat-message-head"><strong>{message.role === "user" ? "You" : respondingAgent?.name ?? "Nexus"}</strong><span>{message.status === "pending" ? <><LoaderCircle size={12} className="spin-icon" /> Working</> : message.status.replace("_", " ")}</span></div>
                <p>{message.content || (message.status === "pending" ? "The mission is running. No response has been generated yet." : "")}</p>
                <small>{formatDate(message.created_at)}{message.mission_id ? ` · mission ${message.mission_id.slice(0, 8)}` : ""}</small>
              </article>;
            }) : <div className="conversation-empty"><div className="empty-illustration messenger-illustration"><MessageCircle size={25} /><span><Sparkles size={13} /></span></div><h3>{activeConversation ? "Start this conversation" : "No conversation selected"}</h3><p>Send a goal to Nexus, or choose a specialist to request a focused response. Results are not presented as verified facts.</p></div>}
          </div>
          <form className="composer" onSubmit={handleSend}><textarea value={draft} onChange={(event) => setDraft(event.target.value)} maxLength={8000} placeholder={`Message ${currentAgent.name}…`} aria-label="Message composer" disabled={sending} /><button className="send-button" type="submit" disabled={sending || !draft.trim()} aria-label="Send message">{sending ? <LoaderCircle size={17} className="spin-icon" /> : <Send size={17} />}</button></form></> : <EmptyState icon={MessageCircle} title="Agent profiles unavailable" detail="Connect to the backend to open a profile." />}
        </section>
      </div>
    </>
  );
}

function CreativeStudio({
  providerStatus,
}: {
  providerStatus: OrchestratorStatus["provider_status"];
}) {
  const [draft, setDraft] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const assistantMessage = [...messages]
    .reverse()
    .find((message) => message.role === "assistant");

  useEffect(() => {
    if (!conversationId || !pending) return;
    const controller = new AbortController();
    const refresh = async () => {
      try {
        const response = await fetchConversationMessages(conversationId, controller.signal);
        setMessages(response.messages);
        const latestAssistant = [...response.messages]
          .reverse()
          .find((message) => message.role === "assistant");
        if (latestAssistant && latestAssistant.status !== "pending") {
          setPending(false);
        }
      } catch (loadError) {
        if (loadError instanceof DOMException && loadError.name === "AbortError") return;
        setError(loadError instanceof Error ? loadError.message : "Unable to load the generated response.");
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 1000);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [conversationId, pending]);

  const handleGenerate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const prompt = draft.trim();
    if (prompt.length < 8 || sending || pending || providerStatus !== "configured") return;
    setSending(true);
    setError(null);
    setMessages([]);
    setConversationId(null);
    try {
      const conversation = await createConversation("Creative Studio");
      const turn = await sendConversationMessage(conversation.id, prompt, "nova");
      const response = await fetchConversationMessages(conversation.id);
      setConversationId(conversation.id);
      setMessages(response.messages);
      setPending(
        turn.status === "accepted"
        && response.messages.some((message) => message.role === "assistant" && message.status === "pending"),
      );
      setDraft("");
    } catch (generationError) {
      setError(generationError instanceof Error ? generationError.message : "Unable to start text generation.");
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <PageHeading
        eyebrow="MODEL-BACKED TEXT CREATION"
        title={<>Creative <span className="text-gradient">studio.</span></>}
        subtitle="Generate concepts and drafts with Nova using the configured backend model. Responses are not independently verified."
        action={<span className={`connection-pill ${providerStatus !== "configured" ? "provider-unavailable" : ""}`}><span />{providerStatus === "configured" ? "Text provider configured" : "AI provider unavailable"}</span>}
      />
      {providerStatus !== "configured" && <div className="mission-alert" role="status"><AlertCircle size={16} />Configure a backend model provider to generate text. No image, audio, or video generation provider is connected.</div>}
      <section className="panel creative-workspace">
        <form onSubmit={handleGenerate}>
          <label htmlFor="creative-brief">Creative brief</label>
          <textarea
            id="creative-brief"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            minLength={8}
            maxLength={8000}
            required
            disabled={sending || pending}
            placeholder="Describe the concept, audience, tone, and format you want Nova to draft…"
          />
          <div className="creative-form-footer">
            <span>Nova · text only · saved to persistent conversation history</span>
            <button className="button button-primary" type="submit" disabled={sending || pending || draft.trim().length < 8 || providerStatus !== "configured"}>
              {sending || pending ? <LoaderCircle size={15} className="spin-icon" /> : <Sparkles size={15} />}
              {sending ? "Starting…" : pending ? "Generating…" : "Generate text"}
            </button>
          </div>
        </form>
        {error && <div className="mission-alert" role="alert"><AlertCircle size={16} />{error}</div>}
        {pending && <LoadingLine label="Nova is working through the shared model-backed execution service…" />}
        {assistantMessage?.status === "completed" && (
          <div className="creative-result">
            <div className="creative-result-heading"><strong>Model-generated draft · not independently verified</strong><span>Nova via Nexus</span></div>
            <p>{assistantMessage.content}</p>
            {conversationId && <small>Saved conversation: {conversationId}</small>}
          </div>
        )}
        {assistantMessage?.status === "failed" && (
          <div className="mission-alert" role="alert"><AlertCircle size={16} />{assistantMessage.content || "The model request failed; no generated result is available."}</div>
        )}
      </section>
      <div className="section-toolbar studio-toolbar"><div><h2>Other media tools</h2><p>Only text generation is connected; unavailable providers remain disabled.</p></div></div>
      <div className="studio-types"><StudioType icon={Sparkles} title="Image generation" detail="No image provider configured" color="pink" /><StudioType icon={AudioLines} title="Audio generation" detail="No audio provider configured" color="violet" /><StudioType icon={FileText} title="Document analysis" detail="No secure document workflow" color="blue" /><StudioType icon={Layers3} title="Design export" detail="No artifact export connected" color="cyan" /></div>
    </>
  );
}

function StudioType({ icon: Icon, title, detail, color }: { icon: LucideIcon; title: string; detail: string; color: string }) {
  return <button className="studio-type" disabled><span className={`studio-type-icon ${color}`}><Icon size={17} /></span><strong>{title}</strong><small>{detail}</small><span className="coming-label">NOT CONNECTED</span></button>;
}

function KnowledgeVault() {
  return (
    <>
      <PageHeading eyebrow="YOUR SECOND BRAIN" title={<>Knowledge <span className="text-gradient">vault.</span></>} subtitle="A home for the context and resources that will power future agent workflows." action={<button className="button button-primary" disabled><Plus size={16} /> Add knowledge</button>} />
      <div className="vault-overview">
        <div className="vault-stat panel"><span className="vault-stat-icon blue"><Database size={17} /></span><div><strong>—</strong><small>Knowledge items</small></div></div>
        <div className="vault-stat panel"><span className="vault-stat-icon violet"><FolderOpen size={17} /></span><div><strong>—</strong><small>Collections</small></div></div>
        <div className="vault-stat panel"><span className="vault-stat-icon cyan"><Activity size={17} /></span><div><strong>Not connected</strong><small>Vector memory</small></div></div>
      </div>
      <section className="panel vault-empty"><div className="empty-illustration vault-illustration"><Database size={24} /><span><Sparkles size={13} /></span></div><div className="eyebrow">A CLEAN SLATE</div><h2>Your knowledge, all in one orbit.</h2><p>Knowledge storage and vector search are not connected yet. Additions won't be uploaded or stored in this preview.</p><button className="button button-secondary" disabled><Plus size={15} /> Knowledge source unavailable</button></section>
    </>
  );
}

function SettingsScreen({
  authEmail,
  apiError,
  apiLoading,
  status,
  usage,
  onRetry,
}: {
  authEmail: string;
  apiError: string | null;
  apiLoading: boolean;
  status: OrchestratorStatus | null;
  usage: UsageSummary | null;
  onRetry: () => void;
}) {
  const apiUrl = import.meta.env.VITE_API_BASE_URL ??
    (import.meta.env.DEV ? "http://localhost:8000/api" : "/api");
  return (
    <>
      <PageHeading eyebrow="YOUR ACCOUNT" title={<>System <span className="text-gradient">settings.</span></>} subtitle="Account and connection details for your NEXORA AI workspace." />
      <div className="settings-layout">
        <nav className="panel settings-nav" aria-label="Settings sections"><a className="settings-link settings-link-active" href="#workspace"><Settings size={16} /> Account</a><a className="settings-link" href="#connections"><Radio size={16} /> Connections</a><a className="settings-link" href="#about"><LifeBuoy size={16} /> About</a></nav>
        <div className="settings-content">
          <section className="panel settings-section" id="workspace"><div className="settings-section-head"><div><h3>Account profile</h3><p>Details for the account currently signed in.</p></div><span className="saved-badge"><Check size={13} /> Active account</span></div><div className="form-row"><label>Email address</label><input value={authEmail} readOnly /></div><div className="form-row"><label>Data access</label><input value="Personal account" readOnly /></div></section>
          <section className="panel settings-section" id="connections"><div className="settings-section-head"><div><h3>API connection</h3><p>Configured connection between this frontend and the NEXORA backend.</p></div><span className={`connection-pill ${apiError ? "connection-offline" : ""}`}><span />{apiLoading ? "Checking" : apiError ? "Disconnected" : "Connected"}</span></div><div className="form-row"><label>API base URL</label><input value={apiUrl} readOnly /><small>Set VITE_API_BASE_URL in frontend/.env.local to override the default.</small></div><div className="about-row"><span>Model provider</span><strong>{status?.provider_name ?? "Not configured"}</strong></div><div className="about-row"><span>Selected model</span><strong>{status?.model_name ?? "—"}</strong></div><p className="settings-note">{status?.provider_message ?? "Provider status is unavailable."} Credentials remain server-side.</p>{apiError && <button className="button button-secondary retry-button" onClick={onRetry}>Retry API connection <ArrowRight size={14} /></button>}</section>
          <section className="panel settings-section"><div className="settings-section-head"><div><h3>Model usage limits</h3><p>Persistent usage for this account and configured per-mission caps.</p></div></div><div className="about-row"><span>Recorded calls</span><strong>{usage?.total_calls ?? "—"}</strong></div><div className="about-row"><span>Completed / failed</span><strong>{usage ? `${usage.completed_calls} / ${usage.failed_calls}` : "—"}</strong></div><div className="about-row"><span>Input / output tokens</span><strong>{usage ? `${usage.input_tokens.toLocaleString()} / ${usage.output_tokens.toLocaleString()}` : "—"}</strong></div><div className="about-row"><span>Calls per mission</span><strong>{status?.max_model_calls_per_mission ?? "—"}</strong></div><div className="about-row"><span>Token budget per mission</span><strong>{status?.max_model_tokens_per_mission.toLocaleString() ?? "—"}</strong></div><div className="about-row"><span>Mission timeout</span><strong>{status?.mission_timeout_seconds ?? "—"} sec</strong></div><p className="settings-note">Usage is scoped to your account. Provider token counts are used when returned; otherwise estimates are recorded.</p></section>
          <section className="panel settings-section" id="about"><div className="settings-section-head"><div><h3>About NEXORA AI</h3><p>Persistent multi-agent application foundation.</p></div><span className="version-pill">BETA</span></div><div className="about-row"><span>Application version</span><strong>0.3.0</strong></div><div className="about-row"><span>Persistence</span><strong>SQLite local · PostgreSQL production</strong></div><div className="about-row"><span>Authentication / ownership</span><strong>Argon2id · account-scoped records</strong></div></section>
        </div>
      </div>
    </>
  );
}

function QuickAction({ icon: Icon, title, detail, color, onClick }: { icon: LucideIcon; title: string; detail: string; color: string; onClick: () => void }) {
  return <button className="quick-action" onClick={onClick}><span className={`quick-icon ${color}`}><Icon size={16} /></span><span><strong>{title}</strong><small>{detail}</small></span><ArrowDownRight size={14} className="quick-arrow" /></button>;
}

function EmptyState({ icon: Icon, title, detail, compact = false }: { icon: LucideIcon; title: string; detail: string; compact?: boolean }) {
  return <div className={`empty-state ${compact ? "empty-state-compact" : ""}`}><div className="empty-illustration"><Icon size={22} /><span><Sparkles size={12} /></span></div><strong>{title}</strong><p>{detail}</p></div>;
}

function LoadingLine({ label }: { label: string }) {
  return <div className="loading-line" role="status"><span className="loading-spinner" />{label}</div>;
}

export default App;
