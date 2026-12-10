import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  CheckCircle2,
  Download,
  Film,
  FolderPlus,
  HardDrive,
  Search,
  ShieldCheck,
  Sparkles,
  Upload,
  Volume2,
  Wand2,
} from 'lucide-react';
import { apiRequest, buildAuthorizedFileUrl } from '../lib/api';
import { useAppStore } from '../stores/appStore';
import {
  Badge,
  BlockedBanner,
  Button,
  EChartBox,
  EmptyState,
  Panel,
  SectionHeader,
  StatCard,
  inputClass,
  labelClass,
} from '../components/ui';

/* =========================================================================
   01 OVERVIEW
   ========================================================================= */
export const OverviewPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, setActiveNav, setActiveProjectId, pushToast } = useAppStore();
  const [ytProjectId, setYtProjectId] = useState<string>('');
  const [ytDomain, setYtDomain] = useState<string>('personal_finance');
  const [ytDuration, setYtDuration] = useState<number>(15);
  const [ytPreset, setYtPreset] = useState<string>('youtube_1080p');
  const [ytBurnCaptions, setYtBurnCaptions] = useState<boolean>(false);
  const [ytCustomAngle, setYtCustomAngle] = useState<string>('');
  const [ytTitle, setYtTitle] = useState<string>('');
  const [ytError, setYtError] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ['overview'],
    queryFn: () => apiRequest('/api/v1/overview'),
  });
  const { data: projects = [] } = useQuery({
    queryKey: ['projects'],
    queryFn: () => apiRequest('/api/v1/projects'),
  });
  const { data: domainsData } = useQuery({
    queryKey: ['script-domains'],
    queryFn: () => apiRequest('/api/v1/scripts/domains'),
  });

  const selectedProjectId = ytProjectId || activeProjectId || projects[0]?.id || '';

  const ytGenMut = useMutation({
    mutationFn: () => {
      if (!selectedProjectId) {
        throw new Error('Create or select a project first before running the YouTube Documentary Generator.');
      }
      return apiRequest(`/api/v1/projects/${selectedProjectId}/generate-youtube-documentary`, {
        method: 'POST',
        body: {
          domain: ytDomain,
          target_duration_minutes: ytDuration,
          preset_key: ytPreset,
          burn_subtitles: ytBurnCaptions,
          custom_angle: ytCustomAngle.trim(),
          title: ytTitle.trim() || null,
        },
      });
    },
    onMutate: () => setYtError(null),
    onSuccess: (res) => {
      setActiveProjectId(res.project_id);
      qc.invalidateQueries({ queryKey: ['overview'] });
      qc.invalidateQueries({ queryKey: ['exports'] });
      qc.invalidateQueries({ queryKey: ['qc'] });
      qc.invalidateQueries({ queryKey: ['scripts'] });
      qc.invalidateQueries({ queryKey: ['timelines'] });
      pushToast(
        'success',
        `YouTube Documentary rendered (${res.export?.encoder_used || 'FFmpeg'}, ${res.export?.duration_seconds || 0}s). Opening Export Center...`
      );
      setActiveNav('exports');
    },
    onError: (e: any) => {
      const msg = e?.message || 'Unable to generate YouTube documentary.';
      setYtError(msg);
      pushToast('error', msg);
    },
  });

  if (isLoading) return <div className="text-xs text-[#94A3B8]">Loading live workstation telemetry...</div>;
  if (error) return <BlockedBanner title="Backend Connection Error" reason={(error as Error).message} />;

  const c = data.counts;
  const hw = data.hardware;
  const disk = data.disk;

  return (
    <div className="space-y-5">
      <SectionHeader
        number="01"
        title="Production Overview"
        description="Real-time local workstation status from persistent SQLite storage. Zero simulated projects, metrics, or revenue figures."
        actions={
          <div className="flex gap-2">
            <Button onClick={() => setActiveNav('projects')}>
              <FolderPlus className="h-3.5 w-3.5" /> New Documentary Project
            </Button>
            <Button variant="secondary" onClick={() => setActiveNav('exports')}>
              <Film className="h-3.5 w-3.5" /> YouTube Export Center
            </Button>
          </div>
        }
      />

      {c.active_projects === 0 && (
        <Panel title="First-Run Onboarding" subtitle="Local-first storage & hardware diagnostics verified">
          <div className="grid md:grid-cols-3 gap-4 text-xs">
            <div className="rounded-lg border border-[#263244] bg-[#0B1018] p-3">
              <div className="font-semibold text-[#38BDF8]">1. Create Project & Import Media</div>
              <p className="mt-1 text-[#94A3B8]">Start a documentary project, search public archives or upload local files, and extract FFprobe metadata + SHA-256 hashes.</p>
            </div>
            <div className="rounded-lg border border-[#263244] bg-[#0B1018] p-3">
              <div className="font-semibold text-[#38BDF8]">2. Verify Rights & Research</div>
              <p className="mt-1 text-[#94A3B8]">Record asset rights in the 11-tier Rights Registry and attach primary sources before generating scripts and narration.</p>
            </div>
            <div className="rounded-lg border border-[#263244] bg-[#0B1018] p-3">
              <div className="font-semibold text-[#38BDF8]">3. Assemble & Render Verified MP4</div>
              <p className="mt-1 text-[#94A3B8]">Edit on the 11-track timeline, add charts & brand kit, and export FFprobe-validated MP4 + provenance & QC reports.</p>
            </div>
          </div>
        </Panel>
      )}

      <Panel
        title="Guided YouTube Documentary Generator"
        subtitle="Chains M03 Rights Check -> Scene Indexing -> Original Script -> Local TTS Narration -> 11-Track Timeline -> FFmpeg/NVENC YouTube MP4 + Full Publishing Package. Auto-publish disabled by default."
        right={<Badge tone={hw.gpu.detected ? 'success' : 'accent'}>{hw.gpu.detected ? `GPU Ready (${hw.hardware_encoders?.[0] || 'NVENC'})` : 'CPU libx264 Ready'}</Badge>}
      >
        <div className="space-y-3">
          {ytError && (
            <div className="space-y-2">
              <BlockedBanner title="YouTube Generator Requirement Not Met" reason={ytError} />
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="secondary" onClick={() => setActiveNav('library')}>
                  <Upload className="h-3.5 w-3.5" /> Open Media Library (04)
                </Button>
                <Button size="sm" variant="secondary" onClick={() => setActiveNav('rights')}>
                  <ShieldCheck className="h-3.5 w-3.5" /> Open Rights Registry (05)
                </Button>
              </div>
            </div>
          )}

          <div className="grid md:grid-cols-4 gap-3">
            <div>
              <label className={labelClass}>Target Project</label>
              <select
                className={inputClass}
                value={selectedProjectId}
                onChange={(e) => {
                  setYtProjectId(e.target.value);
                  if (e.target.value) setActiveProjectId(e.target.value);
                }}
              >
                {projects.length === 0 ? (
                  <option value="">No projects yet — create one in Projects (02)</option>
                ) : (
                  projects.map((p: any) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))
                )}
              </select>
            </div>

            <div>
              <label className={labelClass}>Editorial Niche (16 Domains)</label>
              <select className={inputClass} value={ytDomain} onChange={(e) => setYtDomain(e.target.value)}>
                {(domainsData?.domains || ['personal_finance']).map((d: string) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>

            <div>
              <label className={labelClass}>Target Duration</label>
              <select className={inputClass} value={ytDuration} onChange={(e) => setYtDuration(Number(e.target.value))}>
                {[8, 12, 15, 20, 30, 45, 60, 90, 120, 180].map((m) => (
                  <option key={m} value={m}>{m} minutes</option>
                ))}
              </select>
            </div>

            <div>
              <label className={labelClass}>YouTube Format Preset</label>
              <select className={inputClass} value={ytPreset} onChange={(e) => setYtPreset(e.target.value)}>
                <option value="youtube_1080p">YouTube 1080p (16:9 H.264/AAC)</option>
                <option value="youtube_4k">YouTube 4K UHD (2160p)</option>
                <option value="youtube_720p_fast">YouTube 720p Fast Preview</option>
                <option value="vertical_social_9x16">YouTube Shorts / Vertical (9:16)</option>
                <option value="archival_master">Archival Master (MKV/FLAC)</option>
              </select>
            </div>
          </div>

          <div className="grid md:grid-cols-3 gap-3 items-end">
            <div>
              <label className={labelClass}>Documentary Title Override (Optional)</label>
              <input
                className={inputClass}
                placeholder="Defaults to active project name"
                value={ytTitle}
                onChange={(e) => setYtTitle(e.target.value)}
              />
            </div>
            <div>
              <label className={labelClass}>Custom Editorial Angle (Optional)</label>
              <input
                className={inputClass}
                placeholder="e.g., Focus on practical steps for adults 50+"
                value={ytCustomAngle}
                onChange={(e) => setYtCustomAngle(e.target.value)}
              />
            </div>
            <div className="flex items-center justify-between gap-3">
              <label className="flex items-center gap-2 text-xs text-[#94A3B8] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={ytBurnCaptions}
                  onChange={(e) => setYtBurnCaptions(e.target.checked)}
                  className="rounded border-[#263244] bg-[#0B1018]"
                />
                Burn-in Captions
              </label>
              <Button
                disabled={!selectedProjectId || ytGenMut.isPending}
                onClick={() => ytGenMut.mutate()}
              >
                <Sparkles className="h-3.5 w-3.5" />
                {ytGenMut.isPending ? 'Generating YouTube Package...' : 'Generate YouTube Documentary'}
              </Button>
            </div>
          </div>
        </div>
      </Panel>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatCard label="Active Projects" value={c.active_projects} tone="accent" />
        <StatCard label="Imported Assets" value={c.imported_assets} hint={`${c.approved_footage_hours} approved hrs`} />
        <StatCard label="Pending Rights Reviews" value={c.pending_rights_reviews} tone={c.pending_rights_reviews > 0 ? 'warning' : 'success'} />
        <StatCard label="Completed Exports" value={c.completed_exports} tone="success" />
        <StatCard label="Running / Queued Jobs" value={`${c.running_jobs} / ${c.queued_jobs}`} />
        <StatCard label="Completed / Failed Jobs" value={`${c.completed_jobs} / ${c.failed_jobs}`} tone={c.failed_jobs > 0 ? 'danger' : 'default'} />
        <StatCard label="Available Storage" value={`${disk.free_gb} GB`} hint={disk.storage_root} />
        <StatCard
          label="Compute Hardware"
          value={hw.gpu.detected ? hw.gpu.model : `${hw.cpu_count_logical} vCPU (CPU)`}
          hint={`${hw.ram_available_gb}/${hw.ram_total_gb} GB RAM • ${hw.os}`}
          tone={hw.gpu.detected ? 'success' : 'warning'}
        />
      </div>

      {!hw.gpu.detected && (
        <BlockedBanner
          title="CPU-Only Environment Detected"
          reason="No GPU detected on this host. FFmpeg CPU libx264 rendering, Faster Whisper tiny.en, OpenCV, Tesseract OCR, and local TTS run live; GPU encoders (NVENC/AMF/QSV) and GPU AI upscaling/separation remain honestly BLOCKED."
        />
      )}

      <div className="grid lg:grid-cols-2 gap-4">
        <Panel title="Recent Projects">
          {data.recent_projects.length === 0 ? (
            <EmptyState
              title="No Projects Yet"
              description="Create your first documentary project to begin importing archival footage and generating scripts."
              action={<Button onClick={() => setActiveNav('projects')}>Create Project</Button>}
            />
          ) : (
            <div className="space-y-2">
              {data.recent_projects.map((p: any) => (
                <div key={p.id} className="flex items-center justify-between rounded-lg border border-[#263244] bg-[#0B1018] px-3 py-2.5">
                  <div>
                    <div className="text-xs font-semibold text-[#E5E7EB]">{p.name}</div>
                    <div className="text-[11px] text-[#94A3B8]">{p.topic || 'General documentary'} • {p.target_duration_minutes} min • {p.target_resolution}</div>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      setActiveProjectId(p.id);
                      setActiveNav('timeline');
                    }}
                  >
                    Open
                  </Button>
                </div>
              ))}
            </div>
          )}
        </Panel>

        <Panel title="Recent Verified Exports">
          {data.recent_exports.length === 0 ? (
            <EmptyState
              title="No Rendered Documentaries Yet"
              description="Rendered MP4 documentaries validated by FFprobe will appear here with their provenance manifests and QC reports."
            />
          ) : (
            <div className="space-y-2">
              {data.recent_exports.map((e: any) => (
                <div key={e.id} className="flex items-center justify-between rounded-lg border border-[#263244] bg-[#0B1018] px-3 py-2.5">
                  <div>
                    <div className="text-xs font-semibold text-[#E5E7EB]">{e.title}</div>
                    <div className="text-[11px] text-[#94A3B8]">{e.preset_key} • {e.duration_seconds}s • {e.encoder_used}</div>
                  </div>
                  <Badge tone={e.status === 'COMPLETED' ? 'success' : e.status === 'BLOCKED' ? 'warning' : 'danger'}>{e.status}</Badge>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
};

/* =========================================================================
   02 PROJECTS
   ========================================================================= */
export const ProjectsPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, setActiveProjectId, pushToast } = useAppStore();
  const [name, setName] = useState('');
  const [topic, setTopic] = useState('');
  const [audience, setAudience] = useState('American adults aged 50 and older');
  const [duration, setDuration] = useState(15);
  const [resolution, setResolution] = useState('1080p');

  const { data: projects = [] } = useQuery({
    queryKey: ['projects'],
    queryFn: () => apiRequest('/api/v1/projects'),
  });

  const createMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/projects', {
        method: 'POST',
        body: { name, topic, audience_profile: audience, target_duration_minutes: duration, target_resolution: resolution },
      }),
    onSuccess: (proj) => {
      qc.invalidateQueries({ queryKey: ['projects'] });
      qc.invalidateQueries({ queryKey: ['overview'] });
      setActiveProjectId(proj.id);
      setName('');
      setTopic('');
      pushToast('success', `Project "${proj.name}" created and selected.`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="02"
        title="Projects"
        description="Manage documentary productions (8–180 min, 720p–4K). Deleting a project preserves all original source media."
      />

      <div className="grid lg:grid-cols-3 gap-4">
        <Panel title="Create Documentary Project">
          <div className="space-y-3">
            <div>
              <label className={labelClass}>Project Name</label>
              <input className={inputClass} value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g., How FDIC Deposit Insurance Works" />
            </div>
            <div>
              <label className={labelClass}>Topic / Editorial Focus</label>
              <input className={inputClass} value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="e.g., History of American banking safeguards" />
            </div>
            <div>
              <label className={labelClass}>Target Audience (Editable)</label>
              <input className={inputClass} value={audience} onChange={(e) => setAudience(e.target.value)} />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className={labelClass}>Target Duration (min)</label>
                <input type="number" min={1} max={180} className={inputClass} value={duration} onChange={(e) => setDuration(Number(e.target.value))} />
              </div>
              <div>
                <label className={labelClass}>Export Resolution</label>
                <select className={inputClass} value={resolution} onChange={(e) => setResolution(e.target.value)}>
                  <option value="720p">720p</option>
                  <option value="1080p">1080p</option>
                  <option value="1440p">1440p</option>
                  <option value="4K">4K UHD</option>
                </select>
              </div>
            </div>
            <Button className="w-full" disabled={!name.trim() || createMut.isPending} onClick={() => createMut.mutate()}>
              <FolderPlus className="h-3.5 w-3.5" /> {createMut.isPending ? 'Creating...' : 'Create Project'}
            </Button>
          </div>
        </Panel>

        <Panel title={`All Projects (${projects.length})`} className="lg:col-span-2">
          {projects.length === 0 ? (
            <EmptyState title="No projects created" description="Use the form on the left to initialize a new documentary workspace." />
          ) : (
            <div className="space-y-2">
              {projects.map((p: any) => (
                <div
                  key={p.id}
                  className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3 ${
                    activeProjectId === p.id ? 'border-[#38BDF8] bg-[#172233]' : 'border-[#263244] bg-[#0B1018]'
                  }`}
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-[#E5E7EB]">{p.name}</span>
                      {activeProjectId === p.id && <Badge tone="accent">Active</Badge>}
                    </div>
                    <div className="text-[11px] text-[#94A3B8] mt-0.5">
                      {p.topic || 'No topic set'} • Audience: {p.audience_profile} • {p.target_duration_minutes} min ({p.target_resolution})
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <Button size="sm" variant={activeProjectId === p.id ? 'primary' : 'secondary'} onClick={() => setActiveProjectId(p.id)}>
                      {activeProjectId === p.id ? 'Selected' : 'Select'}
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
};

/* =========================================================================
   03 DISCOVER MEDIA
   ========================================================================= */
export const DiscoverMediaPage: React.FC = () => {
  const { activeProjectId, pushToast } = useAppStore();
  const [connector, setConnector] = useState('internet_archive');
  const [query, setQuery] = useState('american banking history');
  const [directUrl, setDirectUrl] = useState('');
  const [results, setResults] = useState<any>(null);

  const { data: sourcesData } = useQuery({
    queryKey: ['discovery-sources'],
    queryFn: () => apiRequest('/api/v1/discovery/sources'),
  });

  const searchMut = useMutation({
    mutationFn: () => apiRequest('/api/v1/discovery/search', { method: 'POST', body: { connector, query, rows: 12 } }),
    onSuccess: (res) => setResults(res),
    onError: (e: any) => pushToast('error', e.message),
  });

  const downloadMut = useMutation({
    mutationFn: (url: string) =>
      apiRequest('/api/v1/media/download-url', {
        method: 'POST',
        body: { url, project_id: activeProjectId, source_connector: connector },
      }),
    onSuccess: (dl) => pushToast(dl.status === 'COMPLETED' ? 'success' : 'error', `Download ${dl.status}: ${dl.error_message || dl.destination_path}`),
    onError: (e: any) => pushToast('error', e.message),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="03"
        title="Discover Media"
        description="Search verified public-domain & government archive APIs (Internet Archive, Prelinger, FedFlix, NASA, Wikimedia, LOC, Hugging Face) without fabricated records."
      />

      <Panel title="Archive Search">
        <div className="grid md:grid-cols-4 gap-3">
          <div>
            <label className={labelClass}>Source Connector</label>
            <select className={inputClass} value={connector} onChange={(e) => setConnector(e.target.value)}>
              {(sourcesData?.sources || []).map((s: any) => (
                <option key={s.connector_id} value={s.connector_id}>
                  {s.name} ({s.access_mode})
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-2">
            <label className={labelClass}>Keywords / Topic</label>
            <input className={inputClass} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search archival footage..." />
          </div>
          <div className="flex items-end">
            <Button className="w-full" onClick={() => searchMut.mutate()} disabled={searchMut.isPending}>
              <Search className="h-3.5 w-3.5" /> {searchMut.isPending ? 'Searching...' : 'Search Archive'}
            </Button>
          </div>
        </div>
      </Panel>

      <Panel title="Direct Authorized URL Download" subtitle="Never bypasses DRM/paywalls; SSRF-protected and SHA-256 verified">
        <div className="flex gap-2">
          <input className={inputClass} value={directUrl} onChange={(e) => setDirectUrl(e.target.value)} placeholder="https://archive.org/download/..." />
          <Button onClick={() => downloadMut.mutate(directUrl)} disabled={!directUrl.trim() || downloadMut.isPending}>
            <Download className="h-3.5 w-3.5" /> Download
          </Button>
        </div>
      </Panel>

      {results && (
        <Panel title={`Results — ${results.connector} (${results.status})`} subtitle={`Total reported: ${results.total}`}>
          {results.status === 'MANUAL_IMPORT_REQUIRED' && results.manual_workflow && (
            <BlockedBanner
              title={`Manual Import Required for ${results.manual_workflow.name}`}
              reason={`${results.manual_workflow.instructions} Portal: ${results.manual_workflow.portal_url}`}
            />
          )}
          {results.status === 'ERROR' && <BlockedBanner title="Connector Error" reason={results.error} />}
          <div className="grid md:grid-cols-2 gap-3 mt-2">
            {(results.items || []).map((item: any) => (
              <div key={item.external_id} className="rounded-lg border border-[#263244] bg-[#0B1018] p-3 text-xs space-y-1.5">
                <div className="flex items-start justify-between gap-2">
                  <div className="font-semibold text-[#E5E7EB]">{item.title}</div>
                  <Badge tone={item.suggested_classification.startsWith('VERIFIED') ? 'success' : 'warning'}>
                    {item.suggested_classification}
                  </Badge>
                </div>
                <div className="text-[11px] text-[#94A3B8]">
                  {item.source_organization} • {item.creator || 'Creator unspecified'} • {item.date || 'Date n/a'}
                </div>
                <div className="flex items-center justify-between pt-1">
                  {item.original_url && (
                    <a href={item.original_url} target="_blank" rel="noreferrer" className="text-[#38BDF8] hover:underline text-[11px]">
                      Inspect Source Record
                    </a>
                  )}
                  {item.authorized_download_url && (
                    <Button size="sm" variant="secondary" onClick={() => downloadMut.mutate(item.authorized_download_url)}>
                      <Download className="h-3 w-3" /> Import
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Panel>
      )}
    </div>
  );
};

/* =========================================================================
   04 MEDIA LIBRARY
   ========================================================================= */
export const MediaLibraryPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast } = useAppStore();
  const [title, setTitle] = useState('');
  const [classification, setClassification] = useState('USER_OWNED');

  const { data: assets = [] } = useQuery({
    queryKey: ['media', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/media${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  const uploadMut = useMutation({
    mutationFn: async (file: File) => {
      const fd = new FormData();
      fd.append('file', file);
      if (activeProjectId) fd.append('project_id', activeProjectId);
      if (title.trim()) fd.append('title', title.trim());
      fd.append('classification', classification);
      return apiRequest('/api/v1/media/upload', { method: 'POST', body: fd, isFormData: true });
    },
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['media'] });
      qc.invalidateQueries({ queryKey: ['overview'] });
      qc.invalidateQueries({ queryKey: ['rights'] });
      pushToast('success', `Imported "${res.asset.title}" (SHA-256: ${res.asset.sha256.slice(0, 12)}).`);
      setTitle('');
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const overlayMut = useMutation({
    mutationFn: (assetId: string) => apiRequest(`/api/v1/overlays/analyze/${assetId}`, { method: 'POST' }),
    onSuccess: (res) => pushToast('info', `Visual overlay scan found ${res.overlays.length} regions.`),
    onError: (e: any) => pushToast('error', e.message),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="04"
        title="Media Library"
        description="Local nondestructive asset inventory with SHA-256 duplicate checks, FFprobe metadata, thumbnails, and OpenCV/OCR overlay analysis."
      />

      <Panel title="Import Local Media File" subtitle="Original media is copied into immutable originals/ storage without alteration">
        <div className="grid md:grid-cols-3 gap-3 items-end">
          <div>
            <label className={labelClass}>Asset Title (optional)</label>
            <input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Defaults to filename" />
          </div>
          <div>
            <label className={labelClass}>Initial Rights Classification</label>
            <select className={inputClass} value={classification} onChange={(e) => setClassification(e.target.value)}>
              <option value="RIGHTS_UNKNOWN">RIGHTS_UNKNOWN (Requires Review)</option>
              <option value="USER_OWNED">USER_OWNED</option>
              <option value="VERIFIED_PUBLIC_DOMAIN">VERIFIED_PUBLIC_DOMAIN</option>
              <option value="VERIFIED_CC0">VERIFIED_CC0</option>
              <option value="VERIFIED_CC_BY">VERIFIED_CC_BY</option>
              <option value="NONCOMMERCIAL_ONLY">NONCOMMERCIAL_ONLY</option>
              <option value="RESTRICTED">RESTRICTED</option>
            </select>
          </div>
          <div>
            <label className={labelClass}>Select Video / Audio File</label>
            <label className="flex items-center justify-center gap-2 rounded-lg border border-dashed border-[#38BDF8]/50 bg-[#0B1018] px-3 py-2 text-xs text-[#38BDF8] cursor-pointer hover:bg-[#172233]">
              <Upload className="h-3.5 w-3.5" /> Choose File to Import
              <input
                type="file"
                className="hidden"
                accept="video/*,audio/*"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) uploadMut.mutate(f);
                }}
              />
            </label>
          </div>
        </div>
      </Panel>

      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
        {assets.length === 0 ? (
          <div className="md:col-span-2 xl:col-span-3">
            <EmptyState title="Media Library is Empty" description="Upload a local video/audio file above or download an authorized archive item from Discover Media." />
          </div>
        ) : (
          assets.map((a: any) => {
            const thumbUrl = buildAuthorizedFileUrl(a.thumbnail_path);
            return (
              <Panel key={a.id} className="overflow-hidden">
                {thumbUrl && (
                  <img src={thumbUrl} alt={a.title} className="w-full h-36 object-cover rounded-lg mb-3 border border-[#263244]" />
                )}
                <div className="flex items-start justify-between gap-2">
                  <div className="text-xs font-semibold text-[#E5E7EB] truncate">{a.title}</div>
                  <Badge tone={a.rights?.commercial_use_allowed && a.rights?.human_review_status === 'approved' ? 'success' : 'warning'}>
                    {a.rights?.classification || 'RIGHTS_UNKNOWN'}
                  </Badge>
                </div>
                <div className="mt-1.5 text-[11px] font-mono text-[#94A3B8]">
                  {a.media_type.toUpperCase()} • {a.width}x{a.height} • {a.duration_seconds}s • {a.video_codec || a.audio_codec}
                </div>
                <div className="mt-1 text-[10px] font-mono text-[#64748B] truncate">SHA-256: {a.sha256}</div>
                <div className="mt-3 flex gap-2">
                  <Button size="sm" variant="secondary" onClick={() => overlayMut.mutate(a.id)} disabled={a.media_type !== 'video'}>
                    Scan Overlays (M04)
                  </Button>
                </div>
              </Panel>
            );
          })
        )}
      </div>
    </div>
  );
};

/* =========================================================================
   05 RIGHTS REGISTRY
   ========================================================================= */
export const RightsRegistryPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast } = useAppStore();

  const { data } = useQuery({
    queryKey: ['rights', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/rights${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  const updateMut = useMutation({
    mutationFn: ({ assetId, classification, status }: { assetId: string; classification: string; status: string }) =>
      apiRequest(`/api/v1/rights/${assetId}`, {
        method: 'PUT',
        body: { classification, human_review_status: status, evidence_text: `Updated in Rights Registry to ${classification}` },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['rights'] });
      qc.invalidateQueries({ queryKey: ['media'] });
      qc.invalidateQueries({ queryKey: ['overview'] });
      pushToast('success', 'Rights classification and provenance log updated.');
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const records = data?.records || [];
  const classifications = data?.classifications || [];

  return (
    <div className="space-y-5">
      <SectionHeader
        number="05"
        title="Rights & Provenance Registry"
        description="11-tier legal rights tracking. Unknown, Noncommercial, No-Derivatives, and Restricted assets are strictly blocked from commercial exports."
      />
      <Panel title={`Asset License Records (${records.length})`}>
        {records.length === 0 ? (
          <EmptyState title="No Asset License Records" description="Import media assets first to manage their provenance and commercial clearance." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#263244] text-[11px] uppercase text-[#94A3B8]">
                  <th className="py-2 pr-3">Asset</th>
                  <th className="py-2 pr-3">Classification</th>
                  <th className="py-2 pr-3">Review</th>
                  <th className="py-2 pr-3">Commercial Export</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#263244]/60">
                {records.map((r: any) => (
                  <tr key={r.id}>
                    <td className="py-2.5 pr-3">
                      <div className="font-medium text-[#E5E7EB]">{r.asset_title}</div>
                      <div className="text-[10px] font-mono text-[#64748B]">{r.source_organization} • {r.sha256.slice(0, 12)}</div>
                    </td>
                    <td className="py-2.5 pr-3">
                      <select
                        className="rounded border border-[#263244] bg-[#0B1018] px-2 py-1 text-xs"
                        value={r.classification}
                        onChange={(e) => updateMut.mutate({ assetId: r.asset_id, classification: e.target.value, status: r.human_review_status })}
                      >
                        {classifications.map((c: string) => (
                          <option key={c} value={c}>{c}</option>
                        ))}
                      </select>
                    </td>
                    <td className="py-2.5 pr-3">
                      <Badge tone={r.human_review_status === 'approved' ? 'success' : 'warning'}>{r.human_review_status}</Badge>
                    </td>
                    <td className="py-2.5 pr-3">
                      <Badge tone={r.commercial_eligible ? 'success' : 'danger'}>
                        {r.commercial_eligible ? 'CLEARED' : 'BLOCKED'}
                      </Badge>
                    </td>
                    <td className="py-2.5">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => updateMut.mutate({ assetId: r.asset_id, classification: r.classification, status: 'approved' })}
                      >
                        <ShieldCheck className="h-3 w-3" /> Mark Reviewed
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
};

/* =========================================================================
   06 RESTORATION LAB (M05 + M06)
   ========================================================================= */
export const RestorationLabPage: React.FC = () => {
  const { activeProjectId, pushToast } = useAppStore();
  const [assetId, setAssetId] = useState('');
  const [preset, setPreset] = useState('government_archive');
  const [resolution, setResolution] = useState('1080p');
  const [method, setMethod] = useState('ffmpeg_lanczos');
  const [lastResult, setLastResult] = useState<any>(null);

  const { data: assets = [] } = useQuery({
    queryKey: ['media', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/media?media_type=video${activeProjectId ? `&project_id=${activeProjectId}` : ''}`),
  });
  const { data: presetsData } = useQuery({
    queryKey: ['restoration-presets'],
    queryFn: () => apiRequest('/api/v1/restoration/presets'),
  });
  const { data: upscaleOpts } = useQuery({
    queryKey: ['upscale-opts'],
    queryFn: () => apiRequest('/api/v1/upscaling/options'),
  });

  const restoreMut = useMutation({
    mutationFn: () => apiRequest('/api/v1/restoration/run', { method: 'POST', body: { asset_id: assetId || assets[0]?.id, preset } }),
    onSuccess: (res) => {
      setLastResult(res);
      pushToast('success', `Restored video in ${res.elapsed_seconds}s (${res.restoration_fps} fps).`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const upscaleMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/upscaling/run', {
        method: 'POST',
        body: { asset_id: assetId || assets[0]?.id, target_resolution: resolution, method },
      }),
    onSuccess: (res) => {
      setLastResult(res);
      pushToast('success', `Upscaled to ${res.target_width}x${res.target_height} in ${res.elapsed_seconds}s.`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const presets = Object.entries(presetsData?.presets || {});

  return (
    <div className="space-y-5">
      <SectionHeader
        number="06"
        title="Restoration & Resolution Lab"
        description="Modular FFmpeg/OpenCV archival restoration presets (M05) and resumable scaling (M06) with before/after verification."
      />
      <div className="grid lg:grid-cols-2 gap-4">
        <Panel title="M05 Video Restoration">
          <div className="space-y-3">
            <div>
              <label className={labelClass}>Source Video Asset</label>
              <select className={inputClass} value={assetId} onChange={(e) => setAssetId(e.target.value)}>
                <option value="">{assets[0] ? `Default: ${assets[0].title}` : 'No video assets imported'}</option>
                {assets.map((a: any) => (
                  <option key={a.id} value={a.id}>{a.title} ({a.width}x{a.height})</option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelClass}>Restoration Preset</label>
              <select className={inputClass} value={preset} onChange={(e) => setPreset(e.target.value)}>
                {presets.map(([k, v]: any) => (
                  <option key={k} value={k}>{v.name} — {v.description}</option>
                ))}
              </select>
            </div>
            <Button disabled={assets.length === 0 || restoreMut.isPending} onClick={() => restoreMut.mutate()}>
              <Wand2 className="h-3.5 w-3.5" /> {restoreMut.isPending ? 'Restoring...' : 'Run Real Restoration'}
            </Button>
          </div>
        </Panel>

        <Panel title="M06 Resolution Enhancement">
          <div className="space-y-3">
            <div>
              <label className={labelClass}>Target Resolution</label>
              <select className={inputClass} value={resolution} onChange={(e) => setResolution(e.target.value)}>
                <option value="720p">720p (1280x720)</option>
                <option value="1080p">1080p (1920x1080)</option>
                <option value="1440p">1440p (2560x1440)</option>
                <option value="4K">4K UHD (3840x2160)</option>
              </select>
            </div>
            <div>
              <label className={labelClass}>Scaling Method</label>
              <select className={inputClass} value={method} onChange={(e) => setMethod(e.target.value)}>
                {(upscaleOpts?.methods || []).map((m: any) => (
                  <option key={m.id} value={m.id}>{m.name} [{m.status}]</option>
                ))}
              </select>
            </div>
            {method === 'realesrgan_ai' && (
              <BlockedBanner title="Real-ESRGAN AI Upscaling" reason="No GPU detected and weights not installed. Select FFmpeg Lanczos for verified CPU scaling." />
            )}
            <Button disabled={assets.length === 0 || upscaleMut.isPending} onClick={() => upscaleMut.mutate()}>
              <Sparkles className="h-3.5 w-3.5" /> {upscaleMut.isPending ? 'Scaling...' : 'Run Resumable Upscale'}
            </Button>
          </div>
        </Panel>
      </div>

      {lastResult && (
        <Panel title="Verified Processing Output" subtitle={`Output file: ${lastResult.output_path}`}>
          <div className="grid md:grid-cols-2 gap-4">
            {lastResult.before_frame_path && (
              <div>
                <div className="text-xs font-medium text-[#94A3B8] mb-1">Before Restoration</div>
                <img src={buildAuthorizedFileUrl(lastResult.before_frame_path) || ''} alt="Before" className="rounded-lg border border-[#263244] w-full" />
              </div>
            )}
            {lastResult.after_frame_path && (
              <div>
                <div className="text-xs font-medium text-[#38BDF8] mb-1">After Restoration ({lastResult.preset})</div>
                <img src={buildAuthorizedFileUrl(lastResult.after_frame_path) || ''} alt="After" className="rounded-lg border border-[#38BDF8]/50 w-full" />
              </div>
            )}
          </div>
          <pre className="mt-3 rounded-lg bg-[#0B1018] p-3 text-[11px] font-mono text-[#94A3B8] overflow-x-auto">
            {JSON.stringify(lastResult.ffprobe, null, 2)}
          </pre>
        </Panel>
      )}
    </div>
  );
};

/* =========================================================================
   07 AUDIO STUDIO (M07 + M08)
   ========================================================================= */
export const AudioStudioPage: React.FC = () => {
  const { activeProjectId, pushToast } = useAppStore();
  const [assetId, setAssetId] = useState('');
  const [targetLufs, setTargetLufs] = useState(-14.0);
  const [result, setResult] = useState<any>(null);
  const [stemResult, setStemResult] = useState<any>(null);

  const { data: assets = [] } = useQuery({
    queryKey: ['media', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/media${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  const restoreMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/audio/restore', {
        method: 'POST',
        body: { asset_id: assetId || assets[0]?.id, target_lufs: targetLufs },
      }),
    onSuccess: (res) => {
      setResult(res);
      pushToast('success', `Audio restored (${res.duration_seconds}s) in ${res.elapsed_seconds}s.`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const stemMut = useMutation({
    mutationFn: (engine: string) =>
      apiRequest('/api/v1/audio/separate', {
        method: 'POST',
        body: { asset_id: assetId || assets[0]?.id, engine },
      }),
    onSuccess: (res) => {
      setStemResult(res);
      pushToast('info', `Stems extracted via ${res.engine_used}.`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="07"
        title="Audio Restoration & Stem Studio"
        description="FFmpeg noise/hum/click removal, configurable documentary loudness preset (default -14 LUFS; not a mandatory YouTube spec), waveform peaks, and stem separation."
      />

      <div className="grid lg:grid-cols-2 gap-4">
        <Panel title="M07 Audio Restoration">
          <div className="space-y-3">
            <div>
              <label className={labelClass}>Media Asset</label>
              <select className={inputClass} value={assetId} onChange={(e) => setAssetId(e.target.value)}>
                <option value="">{assets[0] ? `Default: ${assets[0].title}` : 'No assets imported'}</option>
                {assets.map((a: any) => <option key={a.id} value={a.id}>{a.title}</option>)}
              </select>
            </div>
            <div>
              <label className={labelClass}>Configurable Loudness Target (LUFS)</label>
              <input type="number" step="0.5" className={inputClass} value={targetLufs} onChange={(e) => setTargetLufs(Number(e.target.value))} />
            </div>
            <Button disabled={assets.length === 0 || restoreMut.isPending} onClick={() => restoreMut.mutate()}>
              <Volume2 className="h-3.5 w-3.5" /> {restoreMut.isPending ? 'Processing Audio...' : 'Restore & Normalize Audio'}
            </Button>
          </div>
        </Panel>

        <Panel title="M08 Stem Separation">
          <div className="space-y-3">
            <BlockedBanner
              title="Demucs Neural Stem Separation"
              reason="Neural separation requires Demucs weights and GPU hardware. DSP frequency/mid-side extraction is available below with documented acoustic limitations."
            />
            <div className="flex gap-2">
              <Button variant="secondary" disabled={assets.length === 0 || stemMut.isPending} onClick={() => stemMut.mutate('ffmpeg_bandpass_midside')}>
                Run DSP Band Split
              </Button>
              <Button variant="ghost" disabled={assets.length === 0} onClick={() => stemMut.mutate('demucs')}>
                Test Demucs Gate
              </Button>
            </div>
          </div>
        </Panel>
      </div>

      {result && (
        <Panel title="Restored Audio Waveform & Diagnostics" subtitle={result.loudness_preset_note}>
          {result.waveform_peaks?.length > 0 && (
            <EChartBox
              height={160}
              option={{
                backgroundColor: 'transparent',
                grid: { left: 30, right: 16, top: 12, bottom: 22 },
                xAxis: { type: 'category', data: result.waveform_peaks.map((_: any, i: number) => i), show: false },
                yAxis: { type: 'value', min: 0, max: 1, splitLine: { lineStyle: { color: '#263244' } } },
                series: [{ type: 'bar', data: result.waveform_peaks, itemStyle: { color: '#38BDF8' } }],
              }}
            />
          )}
          <audio controls className="w-full mt-3" src={buildAuthorizedFileUrl(result.output_path) || ''} />
          <div className="mt-2 text-xs text-[#94A3B8]">
            Max Volume: {result.diagnostics.max_volume_db} dB • Mean: {result.diagnostics.mean_volume_db} dB • Clipping: {result.diagnostics.clipping_detected ? 'YES' : 'NO'}
          </div>
        </Panel>
      )}

      {stemResult && (
        <Panel title="Extracted Audio Stems" subtitle={stemResult.limitations}>
          <div className="grid md:grid-cols-2 gap-3">
            {Object.entries(stemResult.stems).map(([name, path]: any) => (
              <div key={name} className="rounded-lg border border-[#263244] bg-[#0B1018] p-3">
                <div className="text-xs font-semibold text-[#E5E7EB] mb-2">{name}</div>
                <audio controls className="w-full" src={buildAuthorizedFileUrl(path) || ''} />
              </div>
            ))}
          </div>
        </Panel>
      )}
    </div>
  );
};

export { CheckCircle2, HardDrive };
