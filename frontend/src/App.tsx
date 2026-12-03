import { useCallback, useEffect, useState, type ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  AudioLines,
  BookOpen,
  Check,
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
  Menu,
  MessageCircle,
  Network,
  Plus,
  Radio,
  Search,
  Send,
  Settings,
  ShieldCheck,
  Sparkles,
  WandSparkles,
  X,
  type LucideIcon,
} from "lucide-react";
import { fetchAgents } from "./lib/api";
import type { AgentIcon, AgentProfile } from "./types/agent";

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
                <Dashboard agents={agents} loading={loadingAgents} onNavigate={navigate} />
              )}
              {activeScreen === "Agent Universe" && (
                <AgentUniverse agents={agents} loading={loadingAgents} />
              )}
              {activeScreen === "Mission Control" && <MissionControl />}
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
  mobileOpen,
  onClose,
}: {
  activeScreen: Screen;
  onNavigate: (screen: Screen) => void;
  agentCount: number;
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
          <div className="credits-note">AI providers <span>Not connected</span></div>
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
  onNavigate,
}: {
  agents: AgentProfile[];
  loading: boolean;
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
        <StatCard label="Missions completed" value="—" icon={Check} detail="Mission execution not connected" color="blue" />
        <StatCard label="Knowledge items" value="—" icon={Database} detail="No knowledge source connected" color="cyan" />
        <StatCard label="Active workflows" value="—" icon={Activity} detail="No workflows running" color="pink" />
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
          <EmptyState icon={Radio} title="Your mission log is clear" detail="Missions will appear here once orchestration is connected." />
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

function MissionControl() {
  return (
    <>
      <PageHeading eyebrow="WORKFLOW ORCHESTRATION" title={<>Mission <span className="text-gradient">control.</span></>} subtitle="Shape a goal into a coordinated workflow. Execution is not enabled in this foundation." action={<button className="button button-primary" disabled><Plus size={16} /> New mission</button>} />
      <section className="mission-workspace panel">
        <div className="mission-workspace-head"><div className="mission-step"><span>01</span> MISSION BRIEF</div><span className="draft-label">WORKSPACE PREVIEW</span></div>
        <h2>What would you like to accomplish?</h2>
        <p>Mission planning and agent orchestration are not connected yet. No prompt will be sent or processed.</p>
        <textarea disabled placeholder="Describe an outcome, a challenge, or a complex task…" aria-label="Mission brief" />
        <div className="mission-form-foot"><span><ShieldCheck size={14} /> Your input stays in this browser.</span><button className="button button-primary" disabled>Execution unavailable <ArrowRight size={15} /></button></div>
      </section>
      <div className="info-strip"><div className="info-icon"><Cpu size={17} /></div><div><strong>Orchestration layer coming later</strong><p>LangGraph and provider integrations are intentionally not configured in this milestone.</p></div></div>
    </>
  );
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
