import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  BarChart3,
  BookOpen,
  FileText,
  Film,
  Mic,
  Play,
  Plus,
  Redo2,
  Scissors,
  Search,
  Sparkles,
  Trash2,
  Undo2,
} from 'lucide-react';
import { apiRequest, buildAuthorizedFileUrl } from '../lib/api';
import { useAppStore } from '../stores/appStore';
import {
  Badge,
  Button,
  EChartBox,
  EmptyState,
  Panel,
  SectionHeader,
  inputClass,
  labelClass,
} from '../components/ui';

/* =========================================================================
   08 TRANSCRIPTION
   ========================================================================= */
export const TranscriptionPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast } = useAppStore();
  const [assetId, setAssetId] = useState('');
  const [search, setSearch] = useState('');

  const { data: assets = [] } = useQuery({
    queryKey: ['media', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/media${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });
  const { data: transcripts = [] } = useQuery({
    queryKey: ['transcripts', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/transcription${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  const runMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/transcription/run', {
        method: 'POST',
        body: { asset_id: assetId || assets[0]?.id, model_name: 'tiny.en', language: 'en' },
      }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['transcripts'] });
      pushToast('success', `Transcribed ${res.segments.length} segments in ${res.transcript.processing_seconds}s via Faster Whisper.`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="08"
        title="Transcription"
        description="Real local Faster Whisper (tiny.en int8 CPU) transcription with word timestamps, confidence indicators, and TXT/JSON/SRT/VTT/ASS exports."
      />
      <Panel title="Run Faster Whisper Transcription">
        <div className="flex flex-wrap gap-3 items-end">
          <div className="flex-1 min-w-[220px]">
            <label className={labelClass}>Media Asset</label>
            <select className={inputClass} value={assetId} onChange={(e) => setAssetId(e.target.value)}>
              <option value="">{assets[0] ? `Default: ${assets[0].title}` : 'No assets imported'}</option>
              {assets.map((a: any) => <option key={a.id} value={a.id}>{a.title} ({a.duration_seconds}s)</option>)}
            </select>
          </div>
          <Button disabled={assets.length === 0 || runMut.isPending} onClick={() => runMut.mutate()}>
            <FileText className="h-3.5 w-3.5" /> {runMut.isPending ? 'Transcribing...' : 'Transcribe with Faster Whisper'}
          </Button>
        </div>
      </Panel>

      <Panel
        title={`Transcripts (${transcripts.length})`}
        right={<input className="rounded-lg border border-[#263244] bg-[#0B1018] px-3 py-1 text-xs" placeholder="Search transcript text..." value={search} onChange={(e) => setSearch(e.target.value)} />}
      >
        {transcripts.length === 0 ? (
          <EmptyState title="No Transcripts Yet" description="Select an audio or video asset above to generate timestamped transcripts and subtitle files." />
        ) : (
          <div className="space-y-4">
            {transcripts.map((t: any) => (
              <div key={t.id} className="rounded-lg border border-[#263244] bg-[#0B1018] p-3">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-[#263244]">
                  <div className="text-xs font-semibold text-[#E5E7EB]">
                    Engine: {t.engine_name} ({t.model_name}) • Language: {t.language} ({Math.round(t.language_probability * 100)}%)
                  </div>
                  <div className="flex gap-1.5">
                    {Object.keys(t.output_paths_json || {}).map((fmt) => (
                      <Badge key={fmt} tone="accent">{fmt.toUpperCase()}</Badge>
                    ))}
                  </div>
                </div>
                <div className="mt-2 space-y-1.5 max-h-60 overflow-y-auto">
                  {(t.segments || [])
                    .filter((s: any) => !search || s.text.toLowerCase().includes(search.toLowerCase()))
                    .map((s: any) => (
                      <div key={s.id} className="flex items-start gap-3 text-xs">
                        <span className="font-mono text-[11px] text-[#38BDF8] shrink-0">
                          {s.start_seconds.toFixed(1)}s–{s.end_seconds.toFixed(1)}s
                        </span>
                        <span className="text-[#E5E7EB] flex-1">{s.text}</span>
                        <Badge tone="default">{Math.round(s.confidence * 100)}%</Badge>
                      </div>
                    ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
};

/* =========================================================================
   09 SCENE INTELLIGENCE
   ========================================================================= */
export const SceneIntelligencePage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast } = useAppStore();
  const [assetId, setAssetId] = useState('');
  const [query, setQuery] = useState('Historical American bank buildings');
  const [searchResults, setSearchResults] = useState<any[] | null>(null);

  const { data: assets = [] } = useQuery({
    queryKey: ['media-video', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/media?media_type=video${activeProjectId ? `&project_id=${activeProjectId}` : ''}`),
  });
  const { data: scenes = [] } = useQuery({
    queryKey: ['scenes', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/scenes${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  const detectMut = useMutation({
    mutationFn: () => apiRequest(`/api/v1/scenes/detect/${assetId || assets[0]?.id}`, { method: 'POST' }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['scenes'] });
      pushToast('success', `Detected and semantically indexed ${res.length} scenes.`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const searchMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/scenes/search', {
        method: 'POST',
        body: { query, project_id: activeProjectId, limit: 15 },
      }),
    onSuccess: (res) => setSearchResults(res.results),
    onError: (e: any) => pushToast('error', e.message),
  });

  const displayScenes = searchResults !== null ? searchResults : scenes;

  return (
    <div className="space-y-5">
      <SectionHeader
        number="09"
        title="Scene & Semantic Intelligence"
        description="PySceneDetect shot segmentation, OpenCV quality/motion scoring, Tesseract OCR, and local natural-language vector search. AI topic tags are explicitly labeled as inferred."
      />
      <div className="grid lg:grid-cols-2 gap-4">
        <Panel title="Detect & Index Scenes">
          <div className="flex gap-2">
            <select className={inputClass} value={assetId} onChange={(e) => setAssetId(e.target.value)}>
              <option value="">{assets[0] ? `Default: ${assets[0].title}` : 'No video assets'}</option>
              {assets.map((a: any) => <option key={a.id} value={a.id}>{a.title}</option>)}
            </select>
            <Button disabled={assets.length === 0 || detectMut.isPending} onClick={() => detectMut.mutate()}>
              {detectMut.isPending ? 'Indexing...' : 'Detect Scenes'}
            </Button>
          </div>
        </Panel>

        <Panel title="Natural-Language Semantic Search">
          <div className="flex gap-2">
            <input className={inputClass} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search scenes naturally..." />
            <Button onClick={() => searchMut.mutate()}>
              <Search className="h-3.5 w-3.5" /> Search
            </Button>
          </div>
        </Panel>
      </div>

      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
        {displayScenes.length === 0 ? (
          <div className="md:col-span-2 xl:col-span-3">
            <EmptyState title="No Indexed Scenes" description="Run scene detection on an imported video asset to generate thumbnails, OCR, quality scores, and semantic embeddings." />
          </div>
        ) : (
          displayScenes.map((s: any) => {
            const thumb = buildAuthorizedFileUrl(s.thumbnail_path);
            return (
              <Panel key={s.scene_id || s.id}>
                {thumb && <img src={thumb} alt="Scene" className="w-full h-32 object-cover rounded-lg mb-2.5 border border-[#263244]" />}
                <div className="flex items-center justify-between text-xs">
                  <span className="font-mono text-[#38BDF8]">{s.start_seconds}s – {s.end_seconds}s</span>
                  {s.relevance_score !== undefined && <Badge tone="accent">Score: {s.relevance_score}</Badge>}
                  {s.rights_classification && (
                    <Badge tone={s.commercial_eligible ? 'success' : 'warning'}>{s.rights_classification}</Badge>
                  )}
                </div>
                <div className="mt-1.5 flex flex-wrap gap-1">
                  {(s.inferred_topics || s.inferred_topics_json || []).map((t: string) => (
                    <Badge key={t} tone="indigo">inferred: {t}</Badge>
                  ))}
                </div>
                <div className="mt-1.5 text-[11px] text-[#94A3B8]">
                  Quality: {s.visual_quality_score} • Motion: {s.motion_score} • {s.footage_evidence_type}
                </div>
                {s.ocr_text && <div className="mt-1 text-[11px] text-[#CBD5E1] truncate">OCR: {s.ocr_text}</div>}
              </Panel>
            );
          })
        )}
      </div>
    </div>
  );
};

/* =========================================================================
   10 RESEARCH WORKSPACE
   ========================================================================= */
export const ResearchWorkspacePage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast } = useAppStore();
  const [srcTitle, setSrcTitle] = useState('');
  const [srcUrl, setSrcUrl] = useState('');
  const [srcPublisher, setSrcPublisher] = useState('');
  const [srcExcerpt, setSrcExcerpt] = useState('');
  const [claimText, setClaimText] = useState('');
  const [claimStatus, setClaimStatus] = useState('verified');
  const [claimSourceId, setClaimSourceId] = useState('');

  const { data: sources = [] } = useQuery({
    queryKey: ['research-sources', activeProjectId],
    queryFn: () => (activeProjectId ? apiRequest(`/api/v1/research/sources?project_id=${activeProjectId}`) : Promise.resolve([])),
    enabled: Boolean(activeProjectId),
  });
  const { data: claims = [] } = useQuery({
    queryKey: ['research-claims', activeProjectId],
    queryFn: () => (activeProjectId ? apiRequest(`/api/v1/research/claims?project_id=${activeProjectId}`) : Promise.resolve([])),
    enabled: Boolean(activeProjectId),
  });
  const { data: audit } = useQuery({
    queryKey: ['research-audit', activeProjectId],
    queryFn: () => (activeProjectId ? apiRequest(`/api/v1/research/audit/${activeProjectId}`) : Promise.resolve(null)),
    enabled: Boolean(activeProjectId),
  });

  const addSourceMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/research/sources', {
        method: 'POST',
        body: { project_id: activeProjectId, title: srcTitle, url: srcUrl, publisher: srcPublisher, excerpt: srcExcerpt },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['research-sources'] });
      qc.invalidateQueries({ queryKey: ['research-audit'] });
      setSrcTitle(''); setSrcUrl(''); setSrcPublisher(''); setSrcExcerpt('');
      pushToast('success', 'Primary research source recorded and sanitized.');
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const addClaimMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/research/claims', {
        method: 'POST',
        body: {
          project_id: activeProjectId,
          claim_text: claimText,
          source_id: claimSourceId || sources[0]?.id || null,
          verification_status: claimStatus,
          evidence_excerpt: srcExcerpt || 'Documented in linked primary source',
        },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['research-claims'] });
      qc.invalidateQueries({ queryKey: ['research-audit'] });
      setClaimText('');
      pushToast('success', 'Research claim audited and saved.');
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="10"
        title="Research & Factual Verification"
        description="Evidence-backed claim registry prioritizing authoritative sources (.gov/.edu). All external inputs are sanitized against prompt injection; unsupported claims are excluded from verified narration."
      />
      {!activeProjectId ? (
        <EmptyState title="Select a Project First" description="Choose or create a project in Projects (02) to manage research sources and claims." />
      ) : (
        <>
          <div className="grid lg:grid-cols-2 gap-4">
            <Panel title="Add Primary Research Source">
              <div className="space-y-2.5">
                <input className={inputClass} placeholder="Source Title (e.g., FDIC Deposit Insurance Guide)" value={srcTitle} onChange={(e) => setSrcTitle(e.target.value)} />
                <div className="grid grid-cols-2 gap-2">
                  <input className={inputClass} placeholder="URL (https://www.fdic.gov/...)" value={srcUrl} onChange={(e) => setSrcUrl(e.target.value)} />
                  <input className={inputClass} placeholder="Publisher (e.g., FDIC)" value={srcPublisher} onChange={(e) => setSrcPublisher(e.target.value)} />
                </div>
                <textarea rows={2} className={inputClass} placeholder="Verbatim evidence excerpt..." value={srcExcerpt} onChange={(e) => setSrcExcerpt(e.target.value)} />
                <Button disabled={!srcTitle.trim()} onClick={() => addSourceMut.mutate()}>
                  <BookOpen className="h-3.5 w-3.5" /> Save Source
                </Button>
              </div>
            </Panel>

            <Panel title="Record Factual Claim" subtitle={audit ? `Ready for factual narration: ${audit.ready_for_factual_narration ? 'YES' : 'NO (unverified claims present)'}` : ''}>
              <div className="space-y-2.5">
                <textarea rows={2} className={inputClass} placeholder="State a verifiable factual claim..." value={claimText} onChange={(e) => setClaimText(e.target.value)} />
                <div className="grid grid-cols-2 gap-2">
                  <select className={inputClass} value={claimSourceId} onChange={(e) => setClaimSourceId(e.target.value)}>
                    <option value="">{sources[0] ? `Source: ${sources[0].title}` : 'No linked source'}</option>
                    {sources.map((s: any) => <option key={s.id} value={s.id}>{s.title}</option>)}
                  </select>
                  <select className={inputClass} value={claimStatus} onChange={(e) => setClaimStatus(e.target.value)}>
                    <option value="verified">verified</option>
                    <option value="inferred">inferred</option>
                    <option value="disputed">disputed</option>
                    <option value="outdated">outdated</option>
                    <option value="unverified">unverified</option>
                  </select>
                </div>
                <Button disabled={!claimText.trim()} onClick={() => addClaimMut.mutate()}>
                  <Plus className="h-3.5 w-3.5" /> Add Claim
                </Button>
              </div>
            </Panel>
          </div>

          <Panel title={`Claims Registry (${claims.length})`}>
            <div className="space-y-2">
              {claims.map((c: any) => (
                <div key={c.id} className="rounded-lg border border-[#263244] bg-[#0B1018] p-3 text-xs flex items-start justify-between gap-3">
                  <div>
                    <div className="text-[#E5E7EB]">{c.claim_text}</div>
                    {c.contradiction_notes && <div className="text-[#F87171] mt-1">{c.contradiction_notes}</div>}
                    {c.reviewer_notes && <div className="text-[#94A3B8] mt-0.5">{c.reviewer_notes}</div>}
                  </div>
                  <Badge tone={c.verification_status === 'verified' ? 'success' : c.verification_status === 'disputed' ? 'danger' : 'warning'}>
                    {c.verification_status}
                  </Badge>
                </div>
              ))}
            </div>
          </Panel>
        </>
      )}
    </div>
  );
};

/* =========================================================================
   11 SCRIPT STUDIO
   ========================================================================= */
export const ScriptStudioPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast } = useAppStore();
  const [domain, setDomain] = useState('personal_finance');
  const [runtimeMin, setRuntimeMin] = useState(15);

  const { data: domainsData } = useQuery({
    queryKey: ['script-domains'],
    queryFn: () => apiRequest('/api/v1/scripts/domains'),
  });
  const { data: scripts = [] } = useQuery({
    queryKey: ['scripts', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/scripts${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  const genMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/scripts/generate', {
        method: 'POST',
        body: { project_id: activeProjectId, domain, target_duration_minutes: runtimeMin },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['scripts'] });
      pushToast('success', 'Original evidence-grounded script generated.');
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const approveMut = useMutation({
    mutationFn: (scriptId: string) =>
      apiRequest(`/api/v1/scripts/${scriptId}`, {
        method: 'PATCH',
        body: { approval_status: 'approved', change_summary: 'Editorial approval granted' },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['scripts'] });
      pushToast('success', 'Script approved for narration and timeline assembly.');
    },
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="11"
        title="Original Script Studio"
        description="Generates original educational documentary scripts across 16 domains (8–180 min) grounded strictly in verified research claims, with revision tracking and approval workflow."
      />
      {!activeProjectId ? (
        <EmptyState title="Select a Project First" description="Select an active project in Projects (02) to compose original scripts." />
      ) : (
        <>
          <Panel title="Compose Original Script">
            <div className="grid md:grid-cols-3 gap-3 items-end">
              <div>
                <label className={labelClass}>Editorial Domain</label>
                <select className={inputClass} value={domain} onChange={(e) => setDomain(e.target.value)}>
                  {(domainsData?.domains || ['personal_finance']).map((d: string) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className={labelClass}>Target Runtime (minutes)</label>
                <select className={inputClass} value={runtimeMin} onChange={(e) => setRuntimeMin(Number(e.target.value))}>
                  {[8, 15, 20, 30, 45, 60, 90, 120, 180].map((m) => <option key={m} value={m}>{m} minutes</option>)}
                </select>
              </div>
              <Button disabled={genMut.isPending} onClick={() => genMut.mutate()}>
                <Sparkles className="h-3.5 w-3.5" /> {genMut.isPending ? 'Composing...' : 'Generate Original Script'}
              </Button>
            </div>
          </Panel>

          <div className="space-y-4">
            {scripts.map((sc: any) => (
              <Panel
                key={sc.id}
                title={sc.title}
                subtitle={`v${sc.version_number} • ${sc.domain} • Est. ${sc.estimated_duration_seconds}s • Audience: ${sc.audience_profile}`}
                right={
                  <div className="flex items-center gap-2">
                    <Badge tone={sc.approval_status === 'approved' ? 'success' : 'warning'}>{sc.approval_status}</Badge>
                    {sc.approval_status !== 'approved' && (
                      <Button size="sm" onClick={() => approveMut.mutate(sc.id)}>Approve Script</Button>
                    )}
                  </div>
                }
              >
                <div className="space-y-2.5">
                  {(sc.chapters_json || []).map((ch: any) => (
                    <div key={ch.chapter_index} className="rounded-lg border border-[#263244] bg-[#0B1018] p-3 text-xs">
                      <div className="font-semibold text-[#38BDF8]">{ch.title} (~{ch.estimated_seconds}s)</div>
                      <p className="mt-1 text-[#E5E7EB] leading-relaxed">{ch.narration}</p>
                      <div className="mt-1 text-[11px] text-[#94A3B8]">Visual Cue: {ch.visual_cue}</div>
                    </div>
                  ))}
                </div>
              </Panel>
            ))}
          </div>
        </>
      )}
    </div>
  );
};

/* =========================================================================
   12 NARRATION STUDIO
   ========================================================================= */
export const NarrationStudioPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast } = useAppStore();
  const [voiceId, setVoiceId] = useState('en-us');
  const [speed, setSpeed] = useState(1.0);
  const [customText, setCustomText] = useState('');

  const { data: voicesData } = useQuery({ queryKey: ['voices'], queryFn: () => apiRequest('/api/v1/narration/voices') });
  const { data: scripts = [] } = useQuery({
    queryKey: ['scripts', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/scripts${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });
  const { data: segments = [] } = useQuery({
    queryKey: ['narration', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/narration${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  const synthMut = useMutation({
    mutationFn: (opts: { script_id?: string; text?: string }) =>
      apiRequest('/api/v1/narration/synthesize', {
        method: 'POST',
        body: { project_id: activeProjectId, voice_id: voiceId, speed, ...opts },
      }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['narration'] });
      pushToast('success', `Generated ${res.segments.length} normalized narration WAV segment(s).`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  return (
    <div className="space-y-5">
      <SectionHeader
        number="12"
        title="AI Narration Studio"
        description="Local TTS synthesis with loudness normalization, SHA-256 caching, speed control, pronunciation dictionary, and imported human voiceover support."
      />
      {!activeProjectId ? (
        <EmptyState title="Select a Project First" description="Select a project in Projects (02) to synthesize or import narration." />
      ) : (
        <>
          <Panel title="Synthesize Local Narration">
            <div className="grid md:grid-cols-3 gap-3 items-end">
              <div>
                <label className={labelClass}>Local Voice</label>
                <select className={inputClass} value={voiceId} onChange={(e) => setVoiceId(e.target.value)}>
                  {(voicesData?.voices || []).map((v: any) => <option key={v.voice_id} value={v.voice_id}>{v.name}</option>)}
                </select>
              </div>
              <div>
                <label className={labelClass}>Narration Speed ({speed}x)</label>
                <input type="range" min="0.7" max="1.4" step="0.05" className="w-full" value={speed} onChange={(e) => setSpeed(Number(e.target.value))} />
              </div>
              <Button disabled={scripts.length === 0 || synthMut.isPending} onClick={() => synthMut.mutate({ script_id: scripts[0]?.id })}>
                <Mic className="h-3.5 w-3.5" /> Synthesize Active Script
              </Button>
            </div>
            <div className="mt-3 flex gap-2">
              <input className={inputClass} value={customText} onChange={(e) => setCustomText(e.target.value)} placeholder="Or synthesize a single preview sentence..." />
              <Button variant="secondary" disabled={!customText.trim() || synthMut.isPending} onClick={() => synthMut.mutate({ text: customText })}>
                Synthesize Line
              </Button>
            </div>
          </Panel>

          <Panel title={`Generated Narration Segments (${segments.length})`}>
            <div className="space-y-2.5">
              {segments.map((s: any) => (
                <div key={s.id} className="rounded-lg border border-[#263244] bg-[#0B1018] p-3 text-xs space-y-2">
                  <div className="flex justify-between">
                    <span className="font-semibold text-[#E5E7EB]">Chapter {s.chapter_index + 1} • {s.voice_id} ({s.duration_seconds}s)</span>
                    <Badge tone="success">{s.source_type}</Badge>
                  </div>
                  <p className="text-[#94A3B8]">{s.text}</p>
                  <audio controls className="w-full h-8" src={buildAuthorizedFileUrl(s.audio_path) || ''} />
                </div>
              ))}
            </div>
          </Panel>
        </>
      )}
    </div>
  );
};

/* =========================================================================
   13 TIMELINE EDITOR (Primary 4-Pane Nondestructive NLE)
   ========================================================================= */
export const TimelineEditorPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast, setActiveNav } = useAppStore();
  const [selectedTimelineId, setSelectedTimelineId] = useState<string | null>(null);
  const [selectedClipId, setSelectedClipId] = useState<string | null>(null);
  const [zoomPxPerSec, setZoomPxPerSec] = useState(28);
  const [trimDur, setTrimDur] = useState(3.0);

  const { data: timelines = [] } = useQuery({
    queryKey: ['timelines', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/timelines${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });
  const activeTlId = selectedTimelineId || timelines[0]?.id || null;

  const { data: detail } = useQuery({
    queryKey: ['timeline-detail', activeTlId],
    queryFn: () => (activeTlId ? apiRequest(`/api/v1/timelines/${activeTlId}`) : Promise.resolve(null)),
    enabled: Boolean(activeTlId),
  });

  const { data: scripts = [] } = useQuery({
    queryKey: ['scripts', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/scripts${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });
  const { data: assets = [] } = useQuery({
    queryKey: ['media', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/media${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  const assembleMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/timelines/auto-assemble', {
        method: 'POST',
        body: { project_id: activeProjectId, script_id: scripts[0]?.id },
      }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['timelines'] });
      setSelectedTimelineId(res.timeline.id);
      pushToast('success', `Assembled editable 11-track timeline (${res.timeline.duration_seconds}s).`);
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const trimMut = useMutation({
    mutationFn: (clipId: string) =>
      apiRequest(`/api/v1/timelines/${activeTlId}/clips/${clipId}`, {
        method: 'PATCH',
        body: { duration_seconds: trimDur },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['timeline-detail', activeTlId] });
      pushToast('success', 'Clip duration updated nondestructively.');
    },
  });

  const splitMut = useMutation({
    mutationFn: (clip: any) =>
      apiRequest(`/api/v1/timelines/${activeTlId}/clips/${clip.id}/split`, {
        method: 'POST',
        body: { split_at_seconds: clip.start_seconds + clip.duration_seconds / 2 },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['timeline-detail', activeTlId] });
      pushToast('success', 'Clip split at midpoint.');
    },
  });

  const deleteMut = useMutation({
    mutationFn: (clipId: string) =>
      apiRequest(`/api/v1/timelines/${activeTlId}/clips/${clipId}`, { method: 'DELETE' }),
    onSuccess: () => {
      setSelectedClipId(null);
      qc.invalidateQueries({ queryKey: ['timeline-detail', activeTlId] });
      pushToast('info', 'Clip removed from timeline (original media untouched).');
    },
  });

  const undoRedoMut = useMutation({
    mutationFn: (dir: 'undo' | 'redo') => apiRequest(`/api/v1/timelines/${activeTlId}/${dir}`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['timeline-detail', activeTlId] }),
  });

  const renderMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/exports/render', {
        method: 'POST',
        body: { project_id: activeProjectId, timeline_id: activeTlId, preset_key: 'youtube_720p_fast' },
      }),
    onSuccess: (exp) => {
      qc.invalidateQueries({ queryKey: ['exports'] });
      pushToast('success', `Rendered playable MP4 (${exp.duration_seconds}s) in ${exp.render_seconds}s!`);
      setActiveNav('exports');
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  const selectedClip = detail?.clips?.find((c: any) => c.id === selectedClipId) || detail?.clips?.[0];
  const previewAsset = assets.find((a: any) => a.id === selectedClip?.asset_id);

  return (
    <div className="space-y-4">
      <SectionHeader
        number="13"
        title="Documentary Timeline Editor"
        description="Real nondestructive 11-track multitrack NLE. All timeline edits directly alter the compiled FFmpeg render graph."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" disabled={!activeProjectId || scripts.length === 0 || assembleMut.isPending} onClick={() => assembleMut.mutate()}>
              <Sparkles className="h-3.5 w-3.5" /> Auto-Assemble First Cut
            </Button>
            <Button size="sm" variant="secondary" disabled={!activeTlId} onClick={() => undoRedoMut.mutate('undo')}>
              <Undo2 className="h-3.5 w-3.5" /> Undo
            </Button>
            <Button size="sm" variant="secondary" disabled={!activeTlId} onClick={() => undoRedoMut.mutate('redo')}>
              <Redo2 className="h-3.5 w-3.5" /> Redo
            </Button>
            <Button disabled={!activeTlId || renderMut.isPending} onClick={() => renderMut.mutate()}>
              <Play className="h-3.5 w-3.5" /> {renderMut.isPending ? 'Rendering MP4...' : 'Render Documentary'}
            </Button>
          </div>
        }
      />

      {!detail ? (
        <EmptyState
          title="No Active Timeline"
          description="Generate a script and click 'Auto-Assemble First Cut' above to build your 11-track editable documentary timeline."
        />
      ) : (
        <>
          {/* Top 3-pane NLE workspace: Media Bin | Video Preview | Clip Inspector */}
          <div className="grid lg:grid-cols-12 gap-3">
            <Panel title="Media Bin" className="lg:col-span-3">
              <div className="space-y-1.5 max-h-56 overflow-y-auto">
                {assets.map((a: any) => (
                  <div key={a.id} className="rounded border border-[#263244] bg-[#0B1018] px-2.5 py-1.5 text-[11px]">
                    <div className="font-medium text-[#E5E7EB] truncate">{a.title}</div>
                    <div className="text-[#94A3B8] font-mono">{a.duration_seconds}s • {a.rights?.classification}</div>
                  </div>
                ))}
              </div>
            </Panel>

            <Panel
              title={`Preview — ${detail.timeline.name}`}
              subtitle={`${detail.timeline.width}x${detail.timeline.height} @ ${detail.timeline.fps}fps • Total ${detail.timeline.duration_seconds}s`}
              className="lg:col-span-6"
            >
              <div className="aspect-video rounded-lg bg-[#05080F] border border-[#263244] flex items-center justify-center overflow-hidden">
                {previewAsset ? (
                  <video controls className="w-full h-full object-contain" src={buildAuthorizedFileUrl(previewAsset.proxy_path || previewAsset.file_path) || ''} />
                ) : (
                  <div className="text-xs text-[#94A3B8] flex items-center gap-2"><Film className="h-4 w-4" /> Select a video clip on the timeline to preview</div>
                )}
              </div>
            </Panel>

            <Panel title="Clip & Rights Inspector" className="lg:col-span-3">
              {selectedClip ? (
                <div className="space-y-2.5 text-xs">
                  <div className="font-semibold text-[#38BDF8]">{selectedClip.label}</div>
                  <div className="font-mono text-[11px] text-[#94A3B8]">
                    Start: {selectedClip.start_seconds}s • Dur: {selectedClip.duration_seconds}s
                  </div>
                  <Badge tone="indigo">{selectedClip.footage_evidence_type}</Badge>
                  <div>
                    <label className={labelClass}>Trim Duration (sec)</label>
                    <div className="flex gap-1.5">
                      <input type="number" step="0.5" min="0.5" className={inputClass} value={trimDur} onChange={(e) => setTrimDur(Number(e.target.value))} />
                      <Button size="sm" onClick={() => trimMut.mutate(selectedClip.id)}>Apply</Button>
                    </div>
                  </div>
                  <div className="flex gap-2 pt-1">
                    <Button size="sm" variant="secondary" onClick={() => splitMut.mutate(selectedClip)}>
                      <Scissors className="h-3 w-3" /> Split
                    </Button>
                    <Button size="sm" variant="danger" onClick={() => deleteMut.mutate(selectedClip.id)}>
                      <Trash2 className="h-3 w-3" /> Delete
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="text-xs text-[#94A3B8]">Click any clip on the multitrack timeline to inspect and edit.</div>
              )}
            </Panel>
          </div>

          {/* Bottom 11-track Multitrack Timeline */}
          <Panel
            title="Multitrack Timeline (11 Required Tracks)"
            right={
              <div className="flex items-center gap-2 text-xs text-[#94A3B8]">
                <span>Zoom</span>
                <input type="range" min="12" max="60" value={zoomPxPerSec} onChange={(e) => setZoomPxPerSec(Number(e.target.value))} />
              </div>
            }
          >
            <div className="space-y-1.5 overflow-x-auto pb-2">
              {detail.tracks.map((tr: any) => {
                const trackClips = detail.clips.filter((c: any) => c.track_id === tr.id);
                return (
                  <div key={tr.id} className="flex items-center gap-2 min-w-[780px]">
                    <div className="w-40 shrink-0 rounded bg-[#172233] border border-[#263244] px-2.5 py-2 text-[11px] font-medium text-[#E5E7EB]">
                      {tr.name}
                    </div>
                    <div className="relative flex-1 h-9 rounded bg-[#0B1018] border border-[#263244]/80 overflow-hidden">
                      {trackClips.map((c: any) => (
                        <button
                          key={c.id}
                          onClick={() => {
                            setSelectedClipId(c.id);
                            setTrimDur(c.duration_seconds);
                          }}
                          style={{
                            left: `${c.start_seconds * zoomPxPerSec}px`,
                            width: `${Math.max(42, c.duration_seconds * zoomPxPerSec)}px`,
                          }}
                          className={`absolute top-1 bottom-1 rounded px-2 text-left text-[10px] font-medium truncate border transition-colors ${
                            selectedClip?.id === c.id
                              ? 'bg-[#38BDF8]/30 border-[#38BDF8] text-white'
                              : tr.track_type === 'narration'
                              ? 'bg-[#6366F1]/25 border-[#6366F1]/60 text-[#C7D2FE]'
                              : 'bg-[#172233] border-[#334155] text-[#E5E7EB] hover:border-[#38BDF8]/60'
                          }`}
                        >
                          {c.label} ({c.duration_seconds}s)
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          </Panel>
        </>
      )}
    </div>
  );
};

/* =========================================================================
   14 GRAPHICS STUDIO
   ========================================================================= */
export const GraphicsStudioPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeProjectId, pushToast } = useAppStore();
  const [gType, setGType] = useState('bar_chart');
  const [title, setTitle] = useState('FDIC Standard Deposit Insurance Limit History');
  const [dataSource, setDataSource] = useState('Federal Deposit Insurance Corporation (FDIC.gov)');
  const [dateRange, setDateRange] = useState('1934–2008');
  const [units, setUnits] = useState('USD Thousands');
  const [csvText, setCsvText] = useState('Year,Limit\n1934,5\n1950,10\n1974,40\n1980,100\n2008,250');

  const { data: graphics = [] } = useQuery({
    queryKey: ['graphics', activeProjectId],
    queryFn: () => apiRequest(`/api/v1/graphics${activeProjectId ? `?project_id=${activeProjectId}` : ''}`),
  });

  const createMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/graphics', {
        method: 'POST',
        body: {
          project_id: activeProjectId,
          graphic_type: gType,
          title,
          data_source: dataSource,
          date_range: dateRange,
          units,
          csv_text: csvText,
          render_animation: true,
        },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['graphics'] });
      pushToast('success', 'Verified financial graphic PNG + animated MP4 generated.');
    },
    onError: (e: any) => pushToast('error', e.message),
  });

  // Live preview series parsed from CSV
  const rows = csvText.trim().split('\n').slice(1).map((r) => r.split(','));
  const labels = rows.map((r) => r[0]?.trim()).filter(Boolean);
  const values = rows.map((r) => Number(r[1]?.trim() || 0));

  return (
    <div className="space-y-5">
      <SectionHeader
        number="14"
        title="Graphics & Financial Charts Studio"
        description="Interactive Apache ECharts preview + high-DPI Matplotlib/Pillow PNG and animated MP4 overlays. Every factual chart enforces mandatory source provenance."
      />
      {!activeProjectId ? (
        <EmptyState title="Select a Project First" description="Choose an active project to generate exportable documentary charts and graphics." />
      ) : (
        <>
          <div className="grid lg:grid-cols-2 gap-4">
            <Panel title="Chart & Provenance Builder">
              <div className="space-y-2.5">
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className={labelClass}>Graphic Type</label>
                    <select className={inputClass} value={gType} onChange={(e) => setGType(e.target.value)}>
                      <option value="bar_chart">Bar Chart</option>
                      <option value="line_chart">Line Chart</option>
                      <option value="area_chart">Area Chart</option>
                      <option value="pie_chart">Pie Chart</option>
                      <option value="chapter_card">Chapter Card</option>
                      <option value="citation_card">Citation Card</option>
                      <option value="lower_third">Lower Third</option>
                    </select>
                  </div>
                  <div>
                    <label className={labelClass}>Units</label>
                    <input className={inputClass} value={units} onChange={(e) => setUnits(e.target.value)} />
                  </div>
                </div>
                <div>
                  <label className={labelClass}>Title</label>
                  <input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className={labelClass}>Data Source (Mandatory)</label>
                    <input className={inputClass} value={dataSource} onChange={(e) => setDataSource(e.target.value)} />
                  </div>
                  <div>
                    <label className={labelClass}>Date Range</label>
                    <input className={inputClass} value={dateRange} onChange={(e) => setDateRange(e.target.value)} />
                  </div>
                </div>
                <div>
                  <label className={labelClass}>Verified CSV Data (Label,Value)</label>
                  <textarea rows={4} className={`${inputClass} font-mono`} value={csvText} onChange={(e) => setCsvText(e.target.value)} />
                </div>
                <Button disabled={!dataSource.trim() || createMut.isPending} onClick={() => createMut.mutate()}>
                  <BarChart3 className="h-3.5 w-3.5" /> {createMut.isPending ? 'Rendering Graphic...' : 'Render PNG + Animated MP4'}
                </Button>
              </div>
            </Panel>

            <Panel title="Live Apache ECharts Preview" subtitle={`Source: ${dataSource} (${dateRange})`}>
              <EChartBox
                height={270}
                option={{
                  backgroundColor: 'transparent',
                  tooltip: { trigger: 'axis' },
                  grid: { left: 45, right: 20, top: 24, bottom: 32 },
                  xAxis: { type: 'category', data: labels, axisLabel: { color: '#94A3B8' } },
                  yAxis: { type: 'value', axisLabel: { color: '#94A3B8' }, splitLine: { lineStyle: { color: '#263244' } } },
                  series: [{
                    type: gType === 'line_chart' || gType === 'area_chart' ? 'line' : 'bar',
                    areaStyle: gType === 'area_chart' ? { color: 'rgba(56,189,248,0.25)' } : undefined,
                    data: values,
                    itemStyle: { color: '#38BDF8' },
                    lineStyle: { color: '#38BDF8', width: 3 },
                  }],
                }}
              />
            </Panel>
          </div>

          <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
            {graphics.map((g: any) => (
              <Panel key={g.id} title={g.title} subtitle={`Source: ${g.data_source}`}>
                {g.image_path && (
                  <img src={buildAuthorizedFileUrl(g.image_path) || ''} alt={g.title} className="w-full rounded-lg border border-[#263244]" />
                )}
              </Panel>
            ))}
          </div>
        </>
      )}
    </div>
  );
};
