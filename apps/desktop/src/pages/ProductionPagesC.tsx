import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  CheckCircle2,
  Cpu,
  Download,
  Palette,
  Pause,
  Play,
  RefreshCw,
  Settings,
  ShieldCheck,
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
   18 EXPORT CENTER (M21 + M22)
   ========================================================================= */
export const ExportCenterPage: React.FC = () => {
  const { activeProjectId } = useAppStore();
  const { data: exports = [] } = useQuery({
    queryKey: ['exports', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/exports${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });
  const { data: qcReports = [] } = useQuery({
    queryKey: ['qc', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/qc${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="18"
        title="Export Center & Quality Control"
        description="Play FFprobe-validated documentary exports and inspect generated provenance manifests, source credits, subtitles, chapters, and 6-domain QC reports."
      />
      {exports.length === 0 ? (
        <EmptyState title="No Documentary Exports Yet" description="Assemble a timeline in Timeline Editor (13) and render an MP4 documentary to inspect playback and QC results here." />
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
                              <Download className="inline h-3 w-3 mr-1" />{String(p).split('/').pop()}
                            </a>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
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
  const { data: health } = useQuery({ queryKey: ['system-health'], queryFn: () => apiRequest('/api/v1/system/health') });
  const { data: econ } = useQuery({ queryKey: ['economics'], queryFn: () => apiRequest('/api/v1/economics') });

  if (!health || !econ) return <div className="text-xs text-[#94A3B8]">Probing host hardware & production telemetry...</div>;
  const hw = health.hardware;
  const obs = econ.measured_observations;
  const est = econ.hypothetical_estimates;

  return (
    <div className="space-y-5">
      <SectionHeader
        number="20"
        title="System Health & Production Economics"
        description="Live host diagnostics, AI provider execution indicators (local vs. cloud), and measured throughput metrics separated from editable hypothetical calculators."
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatCard label="OS / Arch" value={`${hw.os} ${hw.architecture}`} hint={hw.os_release} />
        <StatCard label="CPU / RAM" value={`${hw.cpu_count_logical} cores / ${hw.ram_total_gb} GB`} hint={`${hw.ram_available_gb} GB free`} />
        <StatCard label="FFmpeg / Tesseract" value={hw.ffmpeg_available && hw.tesseract_available ? 'READY' : 'MISSING'} tone={hw.ffmpeg_available ? 'success' : 'danger'} />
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
