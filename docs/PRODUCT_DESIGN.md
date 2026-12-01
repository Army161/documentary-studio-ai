# Product Design Specification — Documentary Studio AI v1.0.0

## Visual Design Tokens
- **Background Foundation**: `#0B1018`
- **Primary Panel**: `#111827`
- **Elevated Surface**: `#172233`
- **Border Hairline**: `#263244`
- **Primary Accent (Cyan)**: `#38BDF8`
- **Secondary Accent (Indigo)**: `#6366F1`
- **Text Primary / Secondary**: `#E5E7EB` / `#94A3B8`
- **Semantic Status**: Success `#22C55E`, Warning `#F59E0B`, Error `#EF4444`

## Information Architecture (21 Functional Destinations)
All 21 navigation items in the left rail map 1:1 to real FastAPI-backed views:
`01 Overview`, `02 Projects`, `03 Discover Media`, `04 Media Library`, `05 Rights Registry`, `06 Restoration Lab`, `07 Audio Studio`, `08 Transcription`, `09 Scene Intelligence`, `10 Research Workspace`, `11 Script Studio`, `12 Narration Studio`, `13 Timeline Editor`, `14 Graphics Studio`, `15 Brand Kits`, `16 Automation Builder`, `17 Render Queue`, `18 Export Center`, `19 Model Manager`, `20 System Health`, `21 Settings`.

## Primary Editor Layout (`13 Timeline Editor`)
- **Top Toolbar**: Active project selector, Auto-Assemble First Cut, Undo, Redo, Render Documentary.
- **Upper 3-Pane Split**: Left Media Bin (rights & duration badges), Center Video Preview (`<video>` playback via authorized localhost proxy/file URL), Right Clip & Rights Inspector (trim, split, delete, evidence type badge).
- **Lower Multitrack Workspace**: All 11 required tracks (`V1 Primary`, `V2 B-Roll`, `G1 Graphics`, `T1 Titles`, `B1 Branding`, `C1 Credits`, `S1 Subtitles`, `A1 Narration`, `A2 Source Audio`, `A3 Music`, `A4 SFX`) with timeline zoom slider and clip selection.

## Honesty & Empty-State UX Rules
- First-run Overview displays a 3-step onboarding panel and zero fabricated projects, earnings, or processing stats.
- Every unavailable or disabled capability (CPU-only GPU encoders, Ollama, Real-ESRGAN, Demucs, manual-import archives) renders an explicit amber `BlockedBanner` explaining why it is blocked and what alternative is live.
