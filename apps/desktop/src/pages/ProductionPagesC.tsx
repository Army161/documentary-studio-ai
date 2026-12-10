import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  CheckCircle2,
  Copy,
  Cpu,
  Download,
  Palette,
  Pause,
  Play,
  RefreshCw,
  Settings,
  ShieldCheck,
  Sparkles,
  Terminal,
  Workflow,
  XCircle,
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
   15 BRAND KITS
   ========================================================================= */
export const BrandKitsPage: React.FC = () => {
  const qc = useQueryClient();
  const { pushToast } = useAppStore();
  const [channelName, setChannelName] = useState('');
  const [primaryColor, setPrimaryColor] = useState('#38BDF8');
  const [secondaryColor, setSecondaryColor] = useState('#6366F1');
  const [watermarkText, setWatermarkText] = useState('');

  const { data: kits = [] } = useQuery({ queryKey: ['brand-kits'], queryFn: () => apiRequest('/api/v1/brand-kits') });

  const createMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/brand-kits', {
        method: 'POST',
        body: { channel_name: channelName, primary_color: primaryColor, secondary_color: secondaryColor, watermark_text: watermarkText || channelName },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['brand-kits'] });
      setChannelName('');
      setWatermarkText('');
      pushToast('success', 'Channel brand kit created.');
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="15"
        title="Channel Brand Kits"
        description="Reusable multi-channel styling kits preserving third-party archival attribution without claiming ownership over underlying archive footage."
      />
      <div className="grid lg:grid-cols-3 gap-4">
        <Panel title="Create Brand Kit">
          <div className="space-y-3">
            <div>
              <label className={labelClass}>Channel Name</label>
              <input className={inputClass} value={channelName} onChange={(e) => setChannelName(e.target.value)} placeholder="e.g., Clear Record Documentaries" />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className={labelClass}>Primary Color</label>
                <input type="color" className="h-9 w-full rounded bg-[#0B1018] border border-[#263244]" value={primaryColor} onChange={(e) => setPrimaryColor(e.target.value)} />
              </div>
              <div>
                <label className={labelClass}>Secondary Color</label>
                <input type="color" className="h-9 w-full rounded bg-[#0B1018] border border-[#263244]" value={secondaryColor} onChange={(e) => setSecondaryColor(e.target.value)} />
              </div>
            </div>
            <div>
              <label className={labelClass}>Channel Watermark Text</label>
              <input className={inputClass} value={watermarkText} onChange={(e) => setWatermarkText(e.target.value)} placeholder="Defaults to channel name" />
            </div>
            <Button className="w-full" disabled={!channelName.trim()} onClick={() => createMut.mutate()}>
              <Palette className="h-3.5 w-3.5" /> Save Brand Kit
            </Button>
          </div>
        </Panel>

        <Panel title={`Saved Brand Kits (${kits.length})`} className="lg:col-span-2">
          {kits.length === 0 ? (
            <EmptyState title="No Brand Kits Yet" description="Create a brand kit to apply consistent colors, typography, lower thirds, and watermarks to exports." />
          ) : (
            <div className="grid md:grid-cols-2 gap-3">
              {kits.map((k: any) => (
                <div key={k.id} className="rounded-lg border border-[#263244] bg-[#0B1018] p-3 text-xs space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#E5E7EB]">{k.channel_name}</span>
                    <div className="flex gap-1">
                      <span className="h-4 w-4 rounded-full border border-white/20" style={{ background: k.primary_color }} />
                      <span className="h-4 w-4 rounded-full border border-white/20" style={{ background: k.secondary_color }} />
                    </div>
                  </div>
                  <div className="text-[11px] text-[#94A3B8]">Watermark: {k.watermark_text || 'None'} • Font: {k.font_family}</div>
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
   16 AUTOMATION BUILDER
   ========================================================================= */
export const AutomationBuilderPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast } = useAppStore();
  const [wfName, setWfName] = useState('Standard Verified Documentary Pipeline');

  const { data: workflows = [] } = useQuery({
    queryKey: ['workflows', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/workflows${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  const createMut = useMutation({
    mutationFn: () => apiRequest('/api/v1/workflows', { method: 'POST', body: { name: wfName, project_id: activeProjectId } }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['workflows'] });
      pushToast('success', 'Persistent DAG workflow created with rights & script review gates.');
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const approveGateMut = useMutation({
    mutationFn: ({ wfId, nodeKey }: { wfId: string; nodeKey: string }) =>
      apiRequest(`/api/v1/workflows/${wfId}/nodes/${nodeKey}/approve`, { method: 'POST' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['workflows'] });
      pushToast('success', 'Review gate approved.');
    },
  });

  const runMut = useMutation({
    mutationFn: (wfId: string) => apiRequest(`/api/v1/workflows/${wfId}/run`, { method: 'POST' }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['workflows'] });
      pushToast('info', `Workflow execution status: ${res.status}`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="16"
        title="Automation Workflow Builder"
        description="Persistent dependency-graph (DAG) pipelines supporting all 25 node types with mandatory human review gates blocking commercial rendering when unresolved."
      />
      <Panel title="Create Persistent Pipeline">
        <div className="flex gap-2">
          <input className={inputClass} value={wfName} onChange={(e) => setWfName(e.target.value)} />
          <Button onClick={() => createMut.mutate()} disabled={!wfName.trim()}>
            <Workflow className="h-3.5 w-3.5" /> Create DAG Workflow
          </Button>
        </div>
      </Panel>

      <div className="space-y-4">
        {workflows.map((wf: any) => (
          <Panel
            key={wf.id}
            title={wf.name}
            subtitle={`Status: ${wf.status} • Schema v${wf.schema_version}`}
            right={
              <Button size="sm" onClick={() => runMut.mutate(wf.id)} disabled={runMut.isPending}>
                <Play className="h-3.5 w-3.5" /> Run Pipeline
              </Button>
            }
          >
            <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-2.5">
              {(wf.nodes || []).map((n: any) => (
                <div key={n.id} className="rounded-lg border border-[#263244] bg-[#0B1018] p-2.5 text-xs space-y-1.5">
                  <div className="flex items-center justify-between gap-1">
                    <span className="font-semibold text-[#E5E7EB] truncate">{n.label}</span>
                    <Badge tone={n.status === 'COMPLETED' ? 'success' : n.status === 'REVIEW_REQUIRED' || n.status === 'BLOCKED' ? 'warning' : n.status === 'FAILED' ? 'danger' : 'default'}>
                      {n.status}
                    </Badge>
                  </div>
                  <div className="text-[10px] font-mono text-[#94A3B8]">{n.node_type}</div>
                  {n.is_review_gate && !n.gate_approved && (
                    <Button size="sm" variant="secondary" className="w-full" onClick={() => approveGateMut.mutate({ wfId: wf.id, nodeKey: n.node_key })}>
                      <ShieldCheck className="h-3 w-3" /> Approve Gate
                    </Button>
                  )}
                </div>
              ))}
            </div>
          </Panel>
        ))}
      </div>
    </div>
  );
};

/* =========================================================================
   17 RENDER QUEUE (M20 Persistent Processing Scheduler)
   ========================================================================= */
export const RenderQueuePage: React.FC = () => {
  const qc = useQueryClient();
  const { pushToast } = useAppStore();

  const { data: jobs = [], refetch } = useQuery({
    queryKey: ['jobs'],
    queryFn: () => apiRequest('/api/v1/jobs'),
    refetchInterval: 3000,
  });

  const actionMut = useMutation({
    mutationFn: ({ id, action }: { id: string; action: 'cancel' | 'pause' | 'resume' }) =>
      apiRequest(`/api/v1/jobs/${id}/${action}`, { method: 'POST' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['jobs'] });
      pushToast('info', 'Job state updated.');
    },
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="17"
        title="Render & Processing Queue"
        description="SQLite-persisted local job scheduler with dependency resolution, durable checkpoints, crash recovery, and safe cooperative cancellation."
        actions={<Button size="sm" variant="secondary" onClick={() => refetch()}><RefreshCw className="h-3.5 w-3.5" /> Refresh</Button>}
      />
      <Panel title={`Processing Jobs (${jobs.length})`}>
        {jobs.length === 0 ? (
          <EmptyState title="No Background Jobs Yet" description="Async restoration, upscaling, transcription, and documentary render jobs will appear here with real progress and logs." />
        ) : (
          <div className="space-y-2.5">
            {jobs.map((j: any) => (
              <div key={j.id} className="rounded-lg border border-[#263244] bg-[#0B1018] p-3 text-xs space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[#38BDF8]">{j.id.slice(0, 8)}</span>
                    <span className="font-semibold text-[#E5E7EB]">{j.job_type}</span>
                    <Badge tone={j.state === 'COMPLETED' ? 'success' : j.state === 'FAILED' ? 'danger' : j.state === 'RUNNING' ? 'accent' : 'warning'}>
                      {j.state}
                    </Badge>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-[#94A3B8]">{j.progress}% • {j.elapsed_seconds}s</span>
                    {['QUEUED', 'RUNNING', 'BLOCKED'].includes(j.state) && (
                      <Button size="sm" variant="danger" onClick={() => actionMut.mutate({ id: j.id, action: 'cancel' })}>
                        <XCircle className="h-3 w-3" /> Cancel
                      </Button>
                    )}
                    {j.state === 'QUEUED' && (
                      <Button size="sm" variant="secondary" onClick={() => actionMut.mutate({ id: j.id, action: 'pause' })}>
                        <Pause className="h-3 w-3" /> Pause
                      </Button>
                    )}
                    {['PAUSED', 'FAILED', 'CANCELLED'].includes(j.state) && (
                      <Button size="sm" variant="secondary" onClick={() => actionMut.mutate({ id: j.id, action: 'resume' })}>
                        <Play className="h-3 w-3" /> Resume
                      </Button>
                    )}
                  </div>
                </div>
                <div className="h-1.5 w-full rounded bg-[#172233] overflow-hidden">
                  <div className="h-full bg-[#38BDF8] transition-all" style={{ width: `${j.progress}%` }} />
                </div>
                {j.error_details && <div className="text-[#F87171] font-mono text-[11px]">{j.error_details}</div>}
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
};

/* =========================================================================
   18 EXPORT CENTER & YOUTUBE PACKAGE STUDIO (M21 + M22)
   ========================================================================= */
const copyTextSafe = async (text: string, label: string, pushToast: (t: 'success' | 'error' | 'info' | 'warning', m: string) => void) => {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
    pushToast('success', `${label} copied to clipboard.`);
  } catch {
    pushToast('warning', `Unable to access clipboard automatically for ${label}.`);
  }
};

const ExportYoutubeKitPanel: React.FC<{ exportId: string }> = ({ exportId }) => {
  const { pushToast } = useAppStore();
  const [open, setOpen] = useState(true);
  const { data: kit, isLoading } = useQuery({
    queryKey: ['export-youtube-kit', exportId],
    queryFn: () => apiRequest(`/api/v1/exports/${exportId}/youtube-kit`),
    enabled: open,
  });

  const thumbUrl = buildAuthorizedFileUrl(kit?.thumbnail_path);

  return (
    <div className="mt-4 rounded-lg border border-[#263244] bg-[#0B1018] p-3.5 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <div className="text-xs font-semibold text-[#38BDF8]">YouTube Publishing Package Studio</div>
          <div className="text-[11px] text-[#94A3B8]">
            Generated directly from verified export artifacts (Thumbnail, Description, Chapters, Keywords, Credits). Auto-upload disabled by default.
          </div>
        </div>
        <Button size="sm" variant="secondary" onClick={() => setOpen((v) => !v)}>
          {open ? 'Hide Kit' : 'Show YouTube Kit'}
        </Button>
      </div>

      {open && isLoading && <div className="text-xs text-[#94A3B8]">Loading verified YouTube package artifacts...</div>}

      {open && kit && (
        <div className="space-y-3 text-xs">
          <div className="rounded border border-[#FBBF24]/30 bg-[#FBBF24]/5 px-3 py-2 text-[11px] text-[#FBBF24]">
            {kit.editorial_disclaimer}
          </div>

          <div className="grid lg:grid-cols-3 gap-3">
            <div className="space-y-2">
              <div className="font-semibold text-[#E5E7EB]">Generated Thumbnail Preview</div>
              {thumbUrl ? (
                <a href={thumbUrl} target="_blank" rel="noreferrer" className="block">
                  <img
                    src={thumbUrl}
                    alt={`${kit.title} YouTube thumbnail`}
                    className="w-full rounded-lg border border-[#263244] object-cover aspect-video bg-black"
                  />
                </a>
              ) : (
                <div className="rounded-lg border border-[#263244] p-4 text-[11px] text-[#94A3B8]">
                  No Thumbnail.png generated for this export preset.
                </div>
              )}

              <div className="space-y-1.5 pt-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#E5E7EB]">Keyword Suggestions</span>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => copyTextSafe((kit.keyword_suggestions || []).join(', '), 'Keywords', pushToast)}
                  >
                    <Copy className="h-3 w-3" /> Copy Tags
                  </Button>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(kit.keyword_suggestions || []).map((kw: string) => (
                    <Badge key={kw} tone="accent">{kw}</Badge>
                  ))}
                </div>
              </div>
            </div>

            <div className="lg:col-span-2 space-y-3">
              <div>
                <div className="font-semibold text-[#E5E7EB] mb-1.5">Editorial Title Suggestions</div>
                <div className="space-y-1.5">
                  {(kit.title_suggestions || []).map((t: string, idx: number) => (
                    <div key={idx} className="flex items-center justify-between gap-2 rounded border border-[#263244] bg-[#111827] px-2.5 py-1.5">
                      <span className="text-[#E5E7EB] truncate">{t}</span>
                      <Button size="sm" variant="ghost" onClick={() => copyTextSafe(t, `Title #${idx + 1}`, pushToast)}>
                        <Copy className="h-3 w-3" /> Copy
                      </Button>
                    </div>
                  ))}
                </div>
              </div>

              <div className="grid md:grid-cols-2 gap-3">
                <div className="space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#E5E7EB]">YouTube Description</span>
                    <Button size="sm" variant="ghost" onClick={() => copyTextSafe(kit.description || '', 'Description', pushToast)}>
                      <Copy className="h-3 w-3" /> Copy
                    </Button>
                  </div>
                  <pre className="max-h-36 overflow-auto whitespace-pre-wrap rounded border border-[#263244] bg-[#111827] p-2 font-mono text-[11px] text-[#94A3B8]">
                    {kit.description || '(No Description.txt artifact generated)'}
                  </pre>
                </div>

                <div className="space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#E5E7EB]">YouTube Chapters</span>
                    <Button size="sm" variant="ghost" onClick={() => copyTextSafe(kit.chapters || '', 'Chapters', pushToast)}>
                      <Copy className="h-3 w-3" /> Copy
                    </Button>
                  </div>
                  <pre className="max-h-36 overflow-auto whitespace-pre-wrap rounded border border-[#263244] bg-[#111827] p-2 font-mono text-[11px] text-[#94A3B8]">
                    {kit.chapters || '(No Chapters.txt artifact generated)'}
                  </pre>
                </div>
              </div>

              {kit.source_credits && (
                <div className="space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#E5E7EB]">Verified Source Credits & Attribution</span>
                    <Button size="sm" variant="ghost" onClick={() => copyTextSafe(kit.source_credits, 'Source Credits', pushToast)}>
                      <Copy className="h-3 w-3" /> Copy Credits
                    </Button>
                  </div>
                  <pre className="max-h-28 overflow-auto whitespace-pre-wrap rounded border border-[#263244] bg-[#111827] p-2 font-mono text-[11px] text-[#94A3B8]">
                    {kit.source_credits}
                  </pre>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export const ExportCenterPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast } = useAppStore();
  const [selectedTimelineId, setSelectedTimelineId] = useState<string>('');
  const [presetKey, setPresetKey] = useState<string>('youtube_1080p');
  const [renderTitle, setRenderTitle] = useState<string>('');
  const [burnSubtitles, setBurnSubtitles] = useState<boolean>(false);

  const { data: exports = [] } = useQuery({
    queryKey: ['exports', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/exports${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });
  const { data: qcReports = [] } = useQuery({
    queryKey: ['qc', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/qc${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });
  const { data: timelines = [] } = useQuery({
    queryKey: ['timelines', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/timelines${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });
  const { data: presets = [] } = useQuery({
    queryKey: ['export-presets'],
    queryFn: () => apiRequest('/api/v1/exports/presets'),
  });

  const activeTimeline = timelines.find((t: any) => t.id === selectedTimelineId) || timelines[0];

  const renderMut = useMutation({
    mutationFn: () => {
      if (!activeTimeline) {
        throw new Error('Create or auto-assemble a timeline first in Timeline Editor (13) or Overview (01).');
      }
      return apiRequest('/api/v1/exports/render', {
        method: 'POST',
        body: {
          project_id: activeTimeline.project_id,
          timeline_id: activeTimeline.id,
          preset_key: presetKey,
          title: renderTitle.trim() || null,
          burn_subtitles: burnSubtitles,
          commercial_export: true,
        },
      });
    },
    onSuccess: (exp) => {
      qc.invalidateQueries({ queryKey: ['exports'] });
      qc.invalidateQueries({ queryKey: ['qc'] });
      qc.invalidateQueries({ queryKey: ['overview'] });
      setRenderTitle('');
      pushToast('success', `YouTube package rendered (${exp.preset_key}, ${exp.encoder_used}, ${exp.duration_seconds}s).`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="18"
        title="Export Center & YouTube Package Studio"
        description="Render FFprobe-validated YouTube documentaries (1080p, 4K, 720p, Shorts 9:16, Archival Master) and copy verified thumbnails, descriptions, chapters, credits, and 6-domain QC reports."
      />

      <Panel
        title="Render New YouTube Documentary Package"
        subtitle="Real FFmpeg/NVENC render strictly gated by M03 Rights Clearance — generates MP4, Thumbnail.png, Subtitles.srt/vtt, Chapters.txt, Description.txt, Source_Credits.txt, Provenance JSON, and QC report."
      >
        <div className="grid md:grid-cols-4 gap-3 items-end">
          <div>
            <label className={labelClass}>Source Timeline</label>
            <select
              className={inputClass}
              value={activeTimeline?.id || ''}
              onChange={(e) => setSelectedTimelineId(e.target.value)}
            >
              {timelines.length === 0 ? (
                <option value="">No timelines yet</option>
              ) : (
                timelines.map((tl: any) => (
                  <option key={tl.id} value={tl.id}>
                    {tl.name} ({tl.duration_seconds}s)
                  </option>
                ))
              )}
            </select>
          </div>
          <div>
            <label className={labelClass}>Export Preset</label>
            <select className={inputClass} value={presetKey} onChange={(e) => setPresetKey(e.target.value)}>
              {(presets.length > 0
                ? presets
                : [
                    { preset_key: 'youtube_1080p', name: 'YouTube 1080p (H.264 / AAC)' },
                    { preset_key: 'youtube_4k', name: 'YouTube 4K UHD (2160p)' },
                    { preset_key: 'youtube_720p_fast', name: 'YouTube 720p Fast Preview' },
                    { preset_key: 'vertical_social_9x16', name: 'Vertical Social (1080x1920 9:16)' },
                    { preset_key: 'archival_master', name: 'Archival Master (MKV / FLAC)' },
                  ]
              ).map((p: any) => (
                <option key={p.preset_key} value={p.preset_key}>{p.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className={labelClass}>Export Title (Optional)</label>
            <input
              className={inputClass}
              placeholder="Defaults to project name"
              value={renderTitle}
              onChange={(e) => setRenderTitle(e.target.value)}
            />
          </div>
          <div className="flex items-center justify-between gap-2">
            <label className="flex items-center gap-1.5 text-xs text-[#94A3B8] cursor-pointer select-none">
              <input
                type="checkbox"
                checked={burnSubtitles}
                onChange={(e) => setBurnSubtitles(e.target.checked)}
                className="rounded border-[#263244] bg-[#0B1018]"
              />
              Burn Captions
            </label>
            <Button disabled={!activeTimeline || renderMut.isPending} onClick={() => renderMut.mutate()}>
              <Sparkles className="h-3.5 w-3.5" /> {renderMut.isPending ? 'Rendering...' : 'Render YouTube Package'}
            </Button>
          </div>
        </div>
      </Panel>

      {exports.length === 0 ? (
        <EmptyState title="No Documentary Exports Yet" description="Use the Guided YouTube Documentary Generator in Overview (01) or render a timeline above to inspect playback, thumbnails, copy-ready metadata, and QC results here." />
      ) : (
        <div className="space-y-4">
          {exports.map((e: any) => {
            const report = qcReports.find((r: any) => r.export_id === e.id);
            const videoUrl = buildAuthorizedFileUrl(e.video_path);
            return (
              <Panel
                key={e.id}
                title={e.title}
                subtitle={`Preset: ${e.preset_key} • Encoder: ${e.encoder_used} • Duration: ${e.duration_seconds}s • Rendered in ${e.render_seconds}s`}
                right={<Badge tone={e.status === 'COMPLETED' ? 'success' : e.status === 'BLOCKED' ? 'warning' : 'danger'}>{e.status}</Badge>}
              >
                {e.blocked_reason && <BlockedBanner title="Export Blocked" reason={e.blocked_reason} />}
                <div className="grid lg:grid-cols-2 gap-4 mt-2">
                  {videoUrl && e.status === 'COMPLETED' && (
                    <video controls className="w-full rounded-lg border border-[#263244] bg-black" src={videoUrl} />
                  )}
                  <div className="space-y-3 text-xs">
                    {report && (
                      <div className="rounded-lg border border-[#263244] bg-[#0B1018] p-3 space-y-2">
                        <div className="font-semibold text-[#E5E7EB]">6-Domain Quality Control: {report.overall_status}</div>
                        <div className="flex flex-wrap gap-1.5">
                          <Badge tone={report.technical_quality_status === 'PASS' ? 'success' : 'danger'}>Technical: {report.technical_quality_status}</Badge>
                          <Badge tone={report.rights_compliance_status === 'PASS' ? 'success' : 'danger'}>Rights: {report.rights_compliance_status}</Badge>
                          <Badge tone={report.research_verification_status === 'PASS' ? 'success' : 'warning'}>Research: {report.research_verification_status}</Badge>
                          <Badge tone={report.audio_quality_status === 'PASS' ? 'success' : 'danger'}>Audio: {report.audio_quality_status}</Badge>
                          <Badge tone={report.visual_quality_status === 'PASS' ? 'success' : 'warning'}>Visual: {report.visual_quality_status}</Badge>
                          <Badge tone="indigo">Editorial: {report.human_editorial_status}</Badge>
                        </div>
                      </div>
                    )}
                    <div className="rounded-lg border border-[#263244] bg-[#0B1018] p-3">
                      <div className="font-semibold text-[#E5E7EB] mb-1.5">Generated Export Package Artifacts</div>
                      <div className="space-y-1 font-mono text-[11px] text-[#94A3B8]">
                        {Object.entries(e.artifacts_json || {}).map(([k, p]: any) => (
                          <div key={k} className="flex items-center justify-between gap-2">
                            <span className="text-[#38BDF8]">{k}</span>
                            <a href={buildAuthorizedFileUrl(p) || '#'} target="_blank" rel="noreferrer" className="hover:underline truncate max-w-xs">
                              <Download className="inline h-3 w-3 mr-1" />{String(p).split(/[\\/]/).pop()}
                            </a>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
                {e.status === 'COMPLETED' && <ExportYoutubeKitPanel exportId={e.id} />}
              </Panel>
            );
          })}
        </div>
      )}
    </div>
  );
};

/* =========================================================================
   19 MODEL MANAGER (M23)
   ========================================================================= */
export const ModelManagerPage: React.FC = () => {
  const qc = useQueryClient();
  const { pushToast } = useAppStore();

  const { data } = useQuery({ queryKey: ['models'], queryFn: () => apiRequest('/api/v1/models') });

  const toggleMut = useMutation({
    mutationFn: ({ key, enabled }: { key: string; enabled: boolean }) =>
      apiRequest(`/api/v1/models/${key}/toggle?enabled=${enabled}`, { method: 'POST' }),
    onSuccess: (m) => {
      qc.invalidateQueries({ queryKey: ['models'] });
      pushToast('info', `Model ${m.model_key} is now ${m.status}.`);
    },
  });

  const testMut = useMutation({
    mutationFn: (key: string) => apiRequest(`/api/v1/models/${key}/test`, { method: 'POST' }),
    onSuccess: (res) => pushToast(res.compatible_and_ready ? 'success' : 'warning', `${res.model_key}: ${res.status} ${res.blocked_reason || ''}`),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="19"
        title="Local AI Model Manager"
        description="Verified model & weight license registry. Multi-GB models are never downloaded silently; unavailable or disabled models display honest BLOCKED / UNAVAILABLE states."
      />
      <div className="grid md:grid-cols-2 gap-4">
        {(data?.models || []).map((m: any) => (
          <Panel
            key={m.model_key}
            title={m.display_name}
            subtitle={`${m.category} • ${m.version} • ${m.size_mb} MB • Min RAM ${m.min_ram_gb} GB ${m.requires_gpu ? '• GPU Required' : '• CPU Compatible'}`}
            right={
              <Badge tone={m.status === 'INSTALLED' ? 'success' : m.status === 'BLOCKED' || m.status === 'DISABLED_UNAVAILABLE' ? 'warning' : 'default'}>
                {m.status}
              </Badge>
            }
          >
            <div className="space-y-2.5 text-xs">
              <div className="grid grid-cols-2 gap-2 rounded bg-[#0B1018] p-2.5 border border-[#263244] text-[11px]">
                <div><span className="text-[#94A3B8]">Software License:</span> <span className="text-[#E5E7EB]">{m.license.software_license}</span></div>
                <div><span className="text-[#94A3B8]">Weights License:</span> <span className="text-[#E5E7EB]">{m.license.weights_license}</span></div>
                <div><span className="text-[#94A3B8]">Commercial Use:</span> <span className={m.license.commercial_use_permitted ? 'text-[#22C55E]' : 'text-[#EF4444]'}>{m.license.commercial_use_permitted ? 'Permitted' : 'Restricted'}</span></div>
                <div><span className="text-[#94A3B8]">Redistribution:</span> <span className="text-[#E5E7EB]">{m.license.redistribution_permitted ? 'Permitted' : 'Internal Only / Check License'}</span></div>
              </div>
              {m.blocked_reason && <BlockedBanner title={m.status} reason={m.blocked_reason} />}
              <div className="flex gap-2">
                <Button size="sm" variant="secondary" onClick={() => toggleMut.mutate({ key: m.model_key, enabled: !m.enabled })}>
                  {m.enabled ? 'Disable Model' : 'Enable Model'}
                </Button>
                <Button size="sm" variant="ghost" onClick={() => testMut.mutate(m.model_key)}>
                  Run Compatibility Check
                </Button>
              </div>
            </div>
          </Panel>
        ))}
      </div>
    </div>
  );
};

/* =========================================================================
   20 SYSTEM HEALTH & PRODUCTION ECONOMICS (M24)
   ========================================================================= */
export const SystemHealthPage: React.FC = () => {
  const { pushToast } = useAppStore();
  const [probeResult, setProbeResult] = useState<{ tool_id: string; status: string; output: string } | null>(null);

  const { data: health } = useQuery({ queryKey: ['system-health'], queryFn: () => apiRequest('/api/v1/system/health') });
  const { data: econ } = useQuery({ queryKey: ['economics'], queryFn: () => apiRequest('/api/v1/economics') });
  const { data: bridge, refetch: refetchBridge } = useQuery({
    queryKey: ['cli-bridge'],
    queryFn: () => apiRequest('/api/v1/integrations/cli-bridge'),
  });

  const probeMut = useMutation({
    mutationFn: (toolId: string) => apiRequest(`/api/v1/integrations/cli-bridge/${toolId}/probe`, { method: 'POST' }),
    onSuccess: (res) => {
      setProbeResult(res);
      pushToast(res.status === 'OK' ? 'success' : 'warning', `Bridge probe ${res.tool_id}: ${res.status}`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  if (!health || !econ) return <div className="text-xs text-[#94A3B8]">Probing host hardware & production telemetry...</div>;
  const hw = health.hardware;
  const obs = econ.measured_observations;
  const est = econ.hypothetical_estimates;

  return (
    <div className="space-y-5">
      <SectionHeader
        number="20"
        title="System Health & Production Economics"
        description="Live host diagnostics, AI provider execution indicators (local vs. cloud), zero-API-key CLI-Anything/Craft-Anything bridges, and measured throughput metrics separated from editable hypothetical calculators."
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatCard label="OS / Arch" value={`${hw.os} ${hw.architecture}`} hint={hw.os_release} />
        <StatCard label="CPU / RAM" value={`${hw.cpu_count_logical} cores / ${hw.ram_total_gb} GB`} hint={`${hw.ram_available_gb} GB free`} />
        <StatCard label="FFmpeg / Tesseract" value={hw.ffmpeg_available && hw.tesseract_available ? 'READY' : hw.ffmpeg_available ? 'FFMPEG OK' : 'MISSING'} tone={hw.ffmpeg_available ? 'success' : 'danger'} />
        <StatCard label="Storage Used / Cache" value={`${obs.storage_used_mb} MB`} hint={`Cache: ${obs.cache_used_mb} MB`} />
      </div>

      <div className="grid lg:grid-cols-2 gap-4">
        <Panel title="Measured Production Telemetry" subtitle="Observed directly from completed local jobs & exports">
          <EChartBox
            height={220}
            option={{
              backgroundColor: 'transparent',
              grid: { left: 140, right: 20, top: 12, bottom: 24 },
              xAxis: { type: 'value', axisLabel: { color: '#94A3B8' }, splitLine: { lineStyle: { color: '#263244' } } },
              yAxis: {
                type: 'category',
                data: ['Total Jobs', 'Exports Done', 'Source Min', 'Finished Min'],
                axisLabel: { color: '#E5E7EB', fontSize: 11 },
              },
              series: [{
                type: 'bar',
                data: [obs.total_jobs, obs.total_exports_completed, obs.total_source_minutes, obs.total_finished_minutes],
                itemStyle: { color: '#38BDF8' },
              }],
            }}
          />
          <div className="grid grid-cols-2 gap-2 text-xs text-[#94A3B8] mt-2">
            <div>Render Throughput: <span className="text-[#E5E7EB] font-mono">{obs.render_throughput_realtime_x ?? 'n/a'}x</span></div>
            <div>Transcription RTF: <span className="text-[#E5E7EB] font-mono">{obs.transcription_real_time_factor ?? 'n/a'}</span></div>
            <div>Failed Job Rate: <span className="text-[#E5E7EB] font-mono">{(obs.failed_job_rate * 100).toFixed(1)}%</span></div>
            <div>Total Compute: <span className="text-[#E5E7EB] font-mono">{obs.total_compute_seconds}s</span></div>
          </div>
        </Panel>

        <Panel title="AI Providers & Hypothetical Economics Calculator" subtitle={est.disclaimer}>
          <div className="space-y-2 mb-4">
            {(health.ai_providers || []).map((p: any) => (
              <div key={p.provider_id} className="flex items-center justify-between rounded bg-[#0B1018] border border-[#263244] px-3 py-2 text-xs">
                <div>
                  <span className="font-medium text-[#E5E7EB]">{p.name}</span>
                  <Badge className="ml-2" tone={p.execution_mode === 'local' ? 'accent' : 'indigo'}>{p.execution_mode}</Badge>
                </div>
                <Badge tone={p.available ? 'success' : 'warning'}>{p.status}</Badge>
              </div>
            ))}
          </div>
          <div className="rounded-lg border border-[#263244] bg-[#0B1018] p-3 text-xs space-y-1">
            <div className="font-semibold text-[#FBBF24]">Hypothetical Cost / Revenue Estimate (User Assumptions)</div>
            <div className="text-[#94A3B8]">Est. Electricity + Depreciation: <span className="text-[#E5E7EB] font-mono">${est.estimated_total_compute_cost_usd}</span></div>
            <div className="text-[#94A3B8]">Hypothetical Revenue (@ editable RPM): <span className="text-[#E5E7EB] font-mono">${est.hypothetical_revenue_per_video_usd}</span></div>
          </div>
        </Panel>
      </div>

      {bridge && (
        <Panel
          title="Zero-API-Key External Tool Bridge (CLI-Anything + Craft-Anything Clean-Room)"
          subtitle="Connects local creative software via PEP 420 CLI-Anything harnesses and optional read-only Craft-Anything Clean-Room inspection without cloud API keys or MCP servers."
          right={
            <div className="flex items-center gap-2">
              <Badge tone="accent">{bridge.installed_count} / {(bridge.cli_anything_harnesses || []).length} Harnesses Connected</Badge>
              <Button size="sm" variant="secondary" onClick={() => refetchBridge()}>
                <RefreshCw className="h-3 w-3" /> Re-Scan
              </Button>
            </div>
          }
        >
          <div className="space-y-4 text-xs">
            <div className="rounded-lg border border-[#263244] bg-[#0B1018] p-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-semibold text-[#E5E7EB] flex items-center gap-2">
                  <Terminal className="h-3.5 w-3.5 text-[#38BDF8]" />
                  CLI-Anything Hub (`Army161/CLI-Anything`)
                  <Badge tone={bridge.cli_anything_hub?.installed ? 'success' : 'warning'}>
                    {bridge.cli_anything_hub?.status}
                  </Badge>
                </div>
                <div className="text-[11px] text-[#94A3B8] mt-0.5">
                  One-command installer for local creative tool CLI harnesses (Ollama, Shotcut, Kdenlive, Audacity, GIMP, Inkscape, Blender, OBS, VideoCaptioner).
                </div>
              </div>
              <div className="flex items-center gap-2">
                <code className="rounded bg-[#111827] border border-[#263244] px-2 py-1 font-mono text-[11px] text-[#38BDF8]">
                  {bridge.cli_anything_hub?.install_cmd}
                </code>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => copyTextSafe(bridge.cli_anything_hub?.install_cmd || '', 'CLI-Anything Hub install command', pushToast)}
                >
                  <Copy className="h-3 w-3" />
                </Button>
              </div>
            </div>

            <div className="grid md:grid-cols-2 gap-2.5">
              {(bridge.cli_anything_harnesses || []).map((h: any) => (
                <div key={h.id} className="rounded-lg border border-[#263244] bg-[#0B1018] p-3 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-[#E5E7EB]">{h.software}</span>
                      <span className="ml-1.5 font-mono text-[10px] text-[#94A3B8]">{h.id}</span>
                    </div>
                    <Badge tone={h.installed ? 'success' : 'default'}>{h.status}</Badge>
                  </div>
                  <div className="text-[11px] text-[#94A3B8]">{h.role}</div>
                  <div className="flex items-center justify-between gap-2 pt-1">
                    <code className="truncate rounded bg-[#111827] border border-[#263244] px-2 py-0.5 font-mono text-[10px] text-[#94A3B8]">
                      {h.installed ? h.path : h.install_cmd}
                    </code>
                    <div className="flex items-center gap-1 shrink-0">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => copyTextSafe(h.install_cmd, `${h.software} install command`, pushToast)}
                      >
                        <Copy className="h-3 w-3" />
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={probeMut.isPending}
                        onClick={() => probeMut.mutate(h.id)}
                      >
                        Probe
                      </Button>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {bridge.craft_anything && (
              <div className="rounded-lg border border-[#6366F1]/40 bg-[#0B1018] p-3.5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-[#818CF8]" />
                    <span className="font-semibold text-[#E5E7EB]">
                      Craft-Anything Clean-Room Bridge (`{bridge.craft_anything.binary}`)
                    </span>
                    <Badge tone="indigo">{bridge.craft_anything.license}</Badge>
                    <Badge tone={bridge.craft_anything.installed ? 'success' : 'warning'}>
                      {bridge.craft_anything.status}
                    </Badge>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => copyTextSafe(bridge.craft_anything.install_cmd, 'Craft-Anything install command', pushToast)}
                    >
                      <Copy className="h-3 w-3" /> Copy Install
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={probeMut.isPending}
                      onClick={() => probeMut.mutate('craft-anything-cli')}
                    >
                      Probe Clean-Room
                    </Button>
                  </div>
                </div>
                <p className="text-[11px] text-[#94A3B8]">{bridge.craft_anything.security_policy}</p>
                <code className="block overflow-x-auto rounded bg-[#111827] border border-[#263244] px-2.5 py-1.5 font-mono text-[10px] text-[#818CF8]">
                  {bridge.craft_anything.install_cmd}
                </code>
              </div>
            )}

            {probeResult && (
              <div className="rounded-lg border border-[#263244] bg-[#06090F] p-3 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[11px] text-[#38BDF8]">
                    Live Bridge Probe Output — {probeResult.tool_id} ({probeResult.status})
                  </span>
                  <Button size="sm" variant="ghost" onClick={() => setProbeResult(null)}>Dismiss</Button>
                </div>
                <pre className="max-h-40 overflow-auto whitespace-pre-wrap font-mono text-[11px] text-[#94A3B8]">
                  {probeResult.output}
                </pre>
              </div>
            )}
          </div>
        </Panel>
      )}
    </div>
  );
};

/* =========================================================================
   21 SETTINGS
   ========================================================================= */
export const SettingsPage: React.FC = () => {
  const qc = useQueryClient();
  const { pushToast } = useAppStore();
  const { data: settings = [] } = useQuery({ queryKey: ['settings'], queryFn: () => apiRequest('/api/v1/settings') });

  const updateMut = useMutation({
    mutationFn: ({ key, value, category }: { key: string; value: any; category: string }) =>
      apiRequest(`/api/v1/settings/${key}`, { method: 'PUT', body: { value, category } }),
    onSuccess: (s) => {
      qc.invalidateQueries({ queryKey: ['settings'] });
      pushToast('success', `Setting '${s.key}' persisted.`);
    },
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="21"
        title="Application Settings"
        description="Persistent SQLite workstation configuration. Telemetry, cloud AI egress, and automatic publishing remain strictly OFF by default."
      />
      <Panel title="Persisted Configuration">
        <div className="space-y-2.5">
          {settings.map((s: any) => (
            <div key={s.key} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#263244] bg-[#0B1018] p-3 text-xs">
              <div>
                <div className="font-mono font-semibold text-[#E5E7EB]">{s.key} <Badge tone="default" className="ml-1">{s.category}</Badge></div>
                <div className="text-[11px] text-[#94A3B8] mt-0.5">{s.description}</div>
              </div>
              {typeof s.value_json === 'boolean' ? (
                <Button
                  size="sm"
                  variant={s.value_json ? 'primary' : 'secondary'}
                  onClick={() => updateMut.mutate({ key: s.key, value: !s.value_json, category: s.category })}
                >
                  {s.value_json ? 'ENABLED' : 'DISABLED'}
                </Button>
              ) : (
                <div className="font-mono text-[11px] text-[#38BDF8] max-w-md truncate">
                  {typeof s.value_json === 'object' ? JSON.stringify(s.value_json) : String(s.value_json)}
                </div>
              )}
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
};

export { Activity, CheckCircle2, Cpu, Settings };
