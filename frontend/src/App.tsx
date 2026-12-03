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
  ChevronDown,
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
  cancelMission,
  executeMission,
  fetchAgents,
  fetchMissions,
  fetchMissionMessages,
  fetchOrchestratorStatus,
  planMission,
} from "./lib/api";
import type { AgentIcon, AgentProfile } from "./types/agent";
import type {
  Mission,
  MissionMessage,
  OrchestratorStatus,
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
  const [activeScreen, setActiveScreen] = useState<Screen>("Dashboard");
  const [agents, setAgents] = useState<AgentProfile[]>([]);
  const [loadingAgents, setLoadingAgents] = useState(true);
  const [apiError, setApiError] = useState<string | null>(null);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [missions, setMissions] = useState<Mission[]>([]);
  const [loadingMissions, setLoadingMissions] = useState(true);
  const [missionError, setMissionError] = useState<string | null>(null);
  const [orchestratorStatus, setOrchestratorStatus] = useState<OrchestratorStatus | null>(null);

  const loadAgents = useCallback(async (signal?: AbortSignal) => {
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
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadAgents(controller.signal);
    return () => controller.abort();
  }, [loadAgents]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [activeScreen]);

  const refreshMissions = useCallback(async (silent = false) => {
    if (!silent) setLoadingMissions(true);
    try {
      const result = await fetchMissions();
      setMissions(result.missions);
      setMissionError(null);
    } catch (error) {
      setMissionError(error instanceof Error ? error.message : "Unable to load missions.");
    } finally {
      if (!silent) setLoadingMissions(false);
    }
  }, []);

  useEffect(() => {
    void refreshMissions();
    void fetchOrchestratorStatus()
      .then(setOrchestratorStatus)
      .catch(() => setOrchestratorStatus(null));
  }, [refreshMissions]);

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
            <span className="system-status"><span className="preview-dot" /> Local preview</span>
            <div className="user-menu">
              <div className="user-avatar">N</div>
              <div className="user-meta"><strong>Workspace owner</strong><span>Personal workspace</span></div>
              <ChevronDown size={14} className="muted-icon" />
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
                <Dashboard agents={agents} loading={loadingAgents} missions={missions} loadingMissions={loadingMissions} onNavigate={navigate} />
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
                  onRefresh={refreshMissions}
                />
              )}
              {activeScreen === "Agent Messenger" && <AgentMessenger agents={agents} />}
              {activeScreen === "Creative Studio" && <CreativeStudio />}
              {activeScreen === "Knowledge Vault" && <KnowledgeVault />}
              {activeScreen === "Settings" && (
                <SettingsScreen apiError={apiError} apiLoading={loadingAgents} onRetry={() => void loadAgents()} />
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
  providerStatus: "configured" | "provider_not_configured";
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
          <div className="credits-note">AI provider <span>{providerStatus === "configured" ? "Connected" : "Not configured"}</span></div>
        </div>
        <div className="help-link"><CircleHelp size={16} /> Foundation preview</div>
        <div className="sidebar-version"><span className="version-pill">BETA</span> v0.1.0 <span className="version-spacer" /> Foundation build</div>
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
  onNavigate,
}: {
  agents: AgentProfile[];
  loading: boolean;
  missions: Mission[];
  loadingMissions: boolean;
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
        <div className="hero-foot"><span>Agent profiles, ready to explore</span><span>AI providers <strong>not connected</strong></span></div>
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
      <PageHeading eyebrow="THE COLLECTIVE" title={<>Agent <span className="text-gradient">universe.</span></>} subtitle="A roster of specialized profiles, designed to work together when orchestration is enabled." action={<span className="count-chip"><span className="status-dot" /> {loading ? "…" : `${agents.length} profiles`}</span>} />
      <div className="universe-banner"><div className="universe-banner-icon"><Network size={20} /></div><div><strong>Meet your intelligence layer</strong><p>These are configurable profiles, not active AI models. Connect an orchestration layer to put them to work.</p></div><div className="banner-orbit"><div /><div /><div /></div></div>
      <div className="section-toolbar"><div><h2>All profiles <span>{loading ? "…" : agents.length.toString().padStart(2, "0")}</span></h2><p>Specialists configured for future workflows</p></div><label className="search-field"><Search size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search profiles..." aria-label="Search profiles" /></label></div>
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
      <div className="agent-card-foot"><span><Icon size={13} /> Profile only</span><ArrowUpRight size={15} /></div>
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
  onRefresh,
}: {
  agents: AgentProfile[];
  missions: Mission[];
  loading: boolean;
  error: string | null;
  providerStatus: "configured" | "provider_not_configured";
  onRefresh: (silent?: boolean) => Promise<void>;
}) {
  const [goal, setGoal] = useState("");
  const [selectedMissionId, setSelectedMissionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<MissionMessage[]>([]);
  const [messagesError, setMessagesError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const selectedMission =
    missions.find((mission) => mission.id === selectedMissionId) ?? missions[0] ?? null;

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
    if (goal.trim().length < 8) return;
    setSubmitting(true);
    setActionError(null);
    try {
      const mission = await planMission(goal.trim());
      setSelectedMissionId(mission.id);
      setGoal("");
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
        subtitle="Nexus classifies your goal, builds a dependency-aware plan, and runs selected specialist profiles."
        action={<span className={`connection-pill ${providerStatus !== "configured" ? "provider-unavailable" : ""}`}><span />{providerStatus === "configured" ? "Model provider configured" : "AI provider not configured"}</span>}
      />
      {error && <div className="mission-alert" role="alert"><AlertCircle size={16} />{error}</div>}
      {actionError && <div className="mission-alert" role="alert"><AlertCircle size={16} />{actionError}</div>}
      <section className="mission-workspace panel">
        <div className="mission-workspace-head"><div className="mission-step"><span>01</span> MISSION BRIEF</div><span className="draft-label">NEXUS PLANNER</span></div>
        <h2>What would you like to accomplish?</h2>
        <p>Planning uses local intent rules. Without a configured provider, execution returns clearly labelled deterministic scaffolds, not AI-generated deliverables.</p>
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
          <div className="mission-form-foot">
            <span><ShieldCheck size={14} /> Goal is sent to your local NEXORA backend.</span>
            <button className="button button-primary" type="submit" disabled={submitting || goal.trim().length < 8}>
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
                <div className="mission-intent"><span>Category</span><strong>{selectedMission.intent.category.replace("_", " ")}</strong><span>Requirements</span><strong>{selectedMission.requirements.join(" · ")}</strong></div>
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
                          {task.result && <div className={`task-result task-result-${task.result.execution_mode}`}><span>{task.result.execution_mode === "deterministic" ? "DETERMINISTIC SCAFFOLD — NOT AI-GENERATED" : "MODEL PROVIDER RESULT"}</span><p>{task.result.content}</p></div>}
                          {task.error && <div className="task-error"><AlertCircle size={13} />{task.error}</div>}
                        </div>
                        <span className={`subtask-status subtask-status-${task.status}`}>{task.status.replace("_", " ")}</span>
                      </div>
                    ))}
                  </div>
                </div>
                {selectedMission.result && (
                  <div className="mission-result-summary">
                    <strong>{selectedMission.result.execution_mode === "deterministic" ? "Execution finished · deterministic scaffolding only" : "Mission execution completed"}</strong>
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
      <div className="info-strip"><div className="info-icon"><Cpu size={17} /></div><div><strong>One shared execution service</strong><p>Agent profiles do not communicate independently. Nexus assigns tasks to one bounded backend executor and records each message.</p></div></div>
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

function AgentMessenger({ agents }: { agents: AgentProfile[] }) {
  const [selected, setSelected] = useState<string | null>(null);
  const currentAgent = agents.find((agent) => agent.id === selected) ?? agents[0];
  return (
    <>
      <PageHeading eyebrow="DIRECT COLLABORATION" title={<>Agent <span className="text-gradient">messenger.</span></>} subtitle="A focused space for future one-to-one agent conversations." />
      <div className="messenger-layout">
        <section className="panel messenger-roster"><div className="panel-heading"><div><h3>Profiles</h3><p>{agents.length} configured</p></div><Search size={16} className="muted-icon" /></div>
          {agents.map((agent) => <button key={agent.id} className={`roster-item ${currentAgent?.id === agent.id ? "roster-selected" : ""}`} onClick={() => setSelected(agent.id)}><AgentAvatar agent={agent} /><span><strong>{agent.name}</strong><small>{agent.role}</small></span></button>)}
        </section>
        <section className="panel conversation-panel">
          {currentAgent ? <><div className="conversation-head"><AgentAvatar agent={currentAgent} /><div><strong>{currentAgent.name}</strong><span>{currentAgent.role} <i /> Profile only</span></div><Ellipsis size={18} className="muted-icon" aria-hidden="true" /></div>
          <div className="conversation-empty"><div className="empty-illustration messenger-illustration"><MessageCircle size={25} /><span><Sparkles size={13} /></span></div><h3>Conversation not connected</h3><p>{currentAgent.name} is a configured profile, not a running agent. Messaging will be available when orchestration is connected.</p></div>
          <div className="composer"><input disabled placeholder="Messaging is not available yet" aria-label="Message composer" /><button className="send-button" disabled aria-label="Send message"><Send size={17} /></button></div></> : <EmptyState icon={MessageCircle} title="Agent profiles unavailable" detail="Connect to the backend to open a profile." />}
        </section>
      </div>
    </>
  );
}

function CreativeStudio() {
  return (
    <>
      <PageHeading eyebrow="IDEAS INTO ARTIFACTS" title={<>Creative <span className="text-gradient">studio.</span></>} subtitle="A space for future creative workflows, from first spark to polished output." />
      <div className="studio-hero panel"><div className="studio-glow" /><div className="studio-icon"><WandSparkles size={23} /></div><div className="eyebrow">YOUR CREATIVE CANVAS</div><h2>Imagine what's<br /><span className="text-gradient">next.</span></h2><p>Creative generation is not connected. Your ideas won't be sent to a model in this preview.</p><button className="button button-primary" disabled><Plus size={16} /> Generation unavailable</button><div className="studio-decoration"><div><Sparkles size={16} /></div><div><AudioLines size={17} /></div><div><FileText size={16} /></div></div></div>
      <div className="section-toolbar studio-toolbar"><div><h2>Start with a direction</h2><p>Creative tools will appear here when connected</p></div></div>
      <div className="studio-types"><StudioType icon={Sparkles} title="Visual concepts" detail="Art direction & imagery" color="pink" /><StudioType icon={FileText} title="Writing room" detail="Words, stories & ideas" color="blue" /><StudioType icon={AudioLines} title="Sound lab" detail="Audio & sonic identity" color="violet" /><StudioType icon={Layers3} title="Brand system" detail="Identity & design systems" color="cyan" /></div>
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

function SettingsScreen({ apiError, apiLoading, onRetry }: { apiError: string | null; apiLoading: boolean; onRetry: () => void }) {
  const apiUrl = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";
  return (
    <>
      <PageHeading eyebrow="YOUR WORKSPACE" title={<>System <span className="text-gradient">settings.</span></>} subtitle="Configuration for your NEXORA AI foundation." />
      <div className="settings-layout">
        <nav className="panel settings-nav" aria-label="Settings sections"><a className="settings-link settings-link-active" href="#workspace"><Settings size={16} /> Workspace</a><a className="settings-link" href="#connections"><Radio size={16} /> Connections</a><a className="settings-link" href="#about"><LifeBuoy size={16} /> About</a></nav>
        <div className="settings-content">
          <section className="panel settings-section" id="workspace"><div className="settings-section-head"><div><h3>Workspace profile</h3><p>Basic details for this local workspace.</p></div><span className="saved-badge"><Check size={13} /> Local preview</span></div><div className="form-row"><label>Workspace name</label><input value="Personal workspace" readOnly /></div><div className="form-row"><label>Plan</label><input value="Free preview" readOnly /></div></section>
          <section className="panel settings-section" id="connections"><div className="settings-section-head"><div><h3>API connection</h3><p>Frontend connection to your local NEXORA backend.</p></div><span className={`connection-pill ${apiError ? "connection-offline" : ""}`}><span />{apiLoading ? "Checking" : apiError ? "Disconnected" : "Connected"}</span></div><div className="form-row"><label>API base URL</label><input value={apiUrl} readOnly /><small>Set VITE_API_BASE_URL in frontend/.env.local to change this value.</small></div>{apiError && <button className="button button-secondary retry-button" onClick={onRetry}>Retry API connection <ArrowRight size={14} /></button>}</section>
          <section className="panel settings-section" id="about"><div className="settings-section-head"><div><h3>About NEXORA AI</h3><p>Foundation build information.</p></div><span className="version-pill">BETA</span></div><div className="about-row"><span>Application version</span><strong>0.1.0</strong></div><div className="about-row"><span>AI provider</span><strong>Not configured</strong></div><div className="about-row"><span>Persistence</span><strong>Not configured</strong></div></section>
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
