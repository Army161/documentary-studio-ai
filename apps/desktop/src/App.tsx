import React, { useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  BarChart3,
  BookOpen,
  Cpu,
  Download,
  FileText,
  Film,
  FolderKanban,
  Globe,
  HardDrive,
  LayoutDashboard,
  ListChecks,
  Mic,
  Palette,
  Scale,
  ScanEye,
  ScrollText,
  Settings,
  Volume2,
  Wand2,
  Workflow,
  X,
} from 'lucide-react';
import { apiRequest, ensureSessionToken } from './lib/api';
import { NavId, useAppStore } from './stores/appStore';
import {
  AudioStudioPage,
  DiscoverMediaPage,
  MediaLibraryPage,
  OverviewPage,
  ProjectsPage,
  RestorationLabPage,
  RightsRegistryPage,
} from './pages/ProductionPagesA';
import {
  GraphicsStudioPage,
  NarrationStudioPage,
  ResearchWorkspacePage,
  SceneIntelligencePage,
  ScriptStudioPage,
  TimelineEditorPage,
  TranscriptionPage,
} from './pages/ProductionPagesB';
import {
  AutomationBuilderPage,
  BrandKitsPage,
  ExportCenterPage,
  ModelManagerPage,
  RenderQueuePage,
  SettingsPage,
  SystemHealthPage,
} from './pages/ProductionPagesC';

const NAV_ITEMS: { id: NavId; num: string; label: string; icon: React.ComponentType<any>; group: string }[] = [
  { id: 'overview', num: '01', label: 'Overview', icon: LayoutDashboard, group: 'Workspace' },
  { id: 'projects', num: '02', label: 'Projects', icon: FolderKanban, group: 'Workspace' },
  { id: 'discover', num: '03', label: 'Discover Media', icon: Globe, group: 'Ingest & Rights' },
  { id: 'library', num: '04', label: 'Media Library', icon: HardDrive, group: 'Ingest & Rights' },
  { id: 'rights', num: '05', label: 'Rights Registry', icon: Scale, group: 'Ingest & Rights' },
  { id: 'restoration', num: '06', label: 'Restoration Lab', icon: Wand2, group: 'Media Processing' },
  { id: 'audio', num: '07', label: 'Audio Studio', icon: Volume2, group: 'Media Processing' },
  { id: 'transcription', num: '08', label: 'Transcription', icon: FileText, group: 'Media Processing' },
  { id: 'scenes', num: '09', label: 'Scene Intelligence', icon: ScanEye, group: 'Media Processing' },
  { id: 'research', num: '10', label: 'Research Workspace', icon: BookOpen, group: 'Production' },
  { id: 'scripts', num: '11', label: 'Script Studio', icon: ScrollText, group: 'Production' },
  { id: 'narration', num: '12', label: 'Narration Studio', icon: Mic, group: 'Production' },
  { id: 'timeline', num: '13', label: 'Timeline Editor', icon: Film, group: 'Production' },
  { id: 'graphics', num: '14', label: 'Graphics Studio', icon: BarChart3, group: 'Production' },
  { id: 'branding', num: '15', label: 'Brand Kits', icon: Palette, group: 'Production' },
  { id: 'automation', num: '16', label: 'Automation Builder', icon: Workflow, group: 'Delivery' },
  { id: 'queue', num: '17', label: 'Render Queue', icon: ListChecks, group: 'Delivery' },
  { id: 'exports', num: '18', label: 'Export Center', icon: Download, group: 'Delivery' },
  { id: 'models', num: '19', label: 'Model Manager', icon: Cpu, group: 'System' },
  { id: 'health', num: '20', label: 'System Health', icon: Activity, group: 'System' },
  { id: 'settings', num: '21', label: 'Settings', icon: Settings, group: 'System' },
];

export const App: React.FC = () => {
  const { activeNav, setActiveNav, activeProjectId, setActiveProjectId, toasts, dismissToast } = useAppStore();
  const [sessionReady, setSessionReady] = React.useState(false);
  const [sessionError, setSessionError] = React.useState<string | null>(null);

  useEffect(() => {
    ensureSessionToken()
      .then(() => setSessionReady(true))
      .catch((err) => setSessionError(err.message));
  }, []);

  const { data: projects = [] } = useQuery({
    queryKey: ['projects'],
    queryFn: () => apiRequest('/api/v1/projects'),
    enabled: sessionReady,
  });

  useEffect(() => {
    if (!activeProjectId && projects.length > 0) {
      setActiveProjectId(projects[0].id);
    }
  }, [activeProjectId, projects, setActiveProjectId]);

  const renderPage = () => {
    switch (activeNav) {
      case 'overview': return <OverviewPage />;
      case 'projects': return <ProjectsPage />;
      case 'discover': return <DiscoverMediaPage />;
      case 'library': return <MediaLibraryPage />;
      case 'rights': return <RightsRegistryPage />;
      case 'restoration': return <RestorationLabPage />;
      case 'audio': return <AudioStudioPage />;
      case 'transcription': return <TranscriptionPage />;
      case 'scenes': return <SceneIntelligencePage />;
      case 'research': return <ResearchWorkspacePage />;
      case 'scripts': return <ScriptStudioPage />;
      case 'narration': return <NarrationStudioPage />;
      case 'timeline': return <TimelineEditorPage />;
      case 'graphics': return <GraphicsStudioPage />;
      case 'branding': return <BrandKitsPage />;
      case 'automation': return <AutomationBuilderPage />;
      case 'queue': return <RenderQueuePage />;
      case 'exports': return <ExportCenterPage />;
      case 'models': return <ModelManagerPage />;
      case 'health': return <SystemHealthPage />;
      case 'settings': return <SettingsPage />;
    }
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#0B1018] text-[#E5E7EB]">
      {/* Left Navigation Rail — All 21 Destinations */}
      <aside className="w-60 shrink-0 border-r border-[#263244] bg-[#0F1623] flex flex-col">
        <div className="px-4 py-3.5 border-b border-[#263244]">
          <div className="flex items-center gap-2">
            <div className="h-7 w-7 rounded-lg bg-gradient-to-br from-[#38BDF8] to-[#6366F1] flex items-center justify-center font-bold text-xs text-[#0B1018]">
              DS
            </div>
            <div>
              <div className="text-xs font-bold tracking-tight text-[#E5E7EB]">Documentary Studio AI</div>
              <div className="text-[10px] font-mono text-[#38BDF8]">v1.0.0 • LOCAL-FIRST</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto px-2.5 py-2 space-y-0.5" aria-label="Main Workstation Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeNav === item.id;
            return (
              <button
                key={item.id}
                data-nav={item.id}
                onClick={() => setActiveNav(item.id)}
                className={`w-full flex items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors ${
                  active
                    ? 'bg-[#172233] text-[#38BDF8] font-semibold border border-[#38BDF8]/30'
                    : 'text-[#94A3B8] hover:text-[#E5E7EB] hover:bg-[#172233]/60 border border-transparent'
                }`}
              >
                <span className="font-mono text-[10px] opacity-70 w-4">{item.num}</span>
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="border-t border-[#263244] p-3 text-[10px] font-mono text-[#64748B]">
          API: 127.0.0.1:8742 • {sessionReady ? 'AUTH OK' : 'CONNECTING'}
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Workstation Toolbar */}
        <header className="h-12 shrink-0 border-b border-[#263244] bg-[#111827] px-5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="text-[11px] uppercase tracking-wider text-[#94A3B8]">Active Project</span>
            <select
              aria-label="Active Project Selector"
              className="rounded-lg border border-[#263244] bg-[#0B1018] px-3 py-1 text-xs text-[#E5E7EB] min-w-[220px]"
              value={activeProjectId || ''}
              onChange={(e) => setActiveProjectId(e.target.value || null)}
            >
              <option value="">{projects.length === 0 ? 'No projects yet' : 'All Projects'}</option>
              {projects.map((p: any) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>
          <div className="flex items-center gap-2 text-[11px] text-[#94A3B8]">
            <span className="inline-block h-2 w-2 rounded-full bg-[#22C55E]" />
            <span>Localhost Session Authenticated</span>
          </div>
        </header>

        {/* Scrollable Page Content */}
        <main className="flex-1 overflow-y-auto p-6">
          {sessionError ? (
            <div className="rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-4 text-xs text-[#FCA5A5]">
              Backend handshake failed: {sessionError}. Ensure FastAPI is running on http://127.0.0.1:8742.
            </div>
          ) : !sessionReady ? (
            <div className="text-xs text-[#94A3B8]">Authenticating localhost session...</div>
          ) : (
            renderPage()
          )}
        </main>
      </div>

      {/* Toast Notifications */}
      <div className="fixed bottom-4 right-4 z-50 space-y-2 max-w-sm">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`flex items-start gap-2 rounded-lg border px-3 py-2.5 text-xs shadow-lg ${
              t.kind === 'success'
                ? 'border-[#22C55E]/40 bg-[#0B1018] text-[#4ADE80]'
                : t.kind === 'error'
                ? 'border-[#EF4444]/40 bg-[#0B1018] text-[#F87171]'
                : t.kind === 'warning'
                ? 'border-[#F59E0B]/40 bg-[#0B1018] text-[#FBBF24]'
                : 'border-[#38BDF8]/40 bg-[#0B1018] text-[#7DD3FC]'
            }`}
          >
            <span className="flex-1">{t.text}</span>
            <button onClick={() => dismissToast(t.id)} aria-label="Dismiss notification">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};

export default App;
