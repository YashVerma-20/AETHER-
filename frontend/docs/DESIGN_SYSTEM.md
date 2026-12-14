# AETHER design system

Tokens live in two mirrored places: `tailwind.config.ts` (utility classes) and `src/styles/index.css` (CSS variables and surface classes). Change both together.

## Colour
The identity uses exactly three colours. Do not add accent colours.

| Token | Hex | Role |
|---|---|---|
| `bone` | `#E8E4DA` | Primary text, headings, completed agents, Group B |
| `slateblue` | `#8FA3B8` | Secondary text, data marks, edges, Group A |
| `brass` | `#C9A86A` | Primary action, active and selected states, adaptive evidence, Group C, Pareto frontier |

Foundation neutrals (`ink-950` … `ink-400`) carry surfaces, borders and muted text.

Status colours exist only for operational state and always appear with an icon and label: `status.ok #8DB596`, `status.warn #D08C5B`, `status.fail #C97070`.

### Group encoding
Groups are never distinguished by colour alone.

| Group | Colour | Line | Marker |
|---|---|---|---|
| A fixed | slate blue | dotted `2 5` | triangle |
| B heuristic | bone | dashed `8 5` | square |
| C adaptive | brass | solid, slightly heavier | circle |

Defined once in `src/utils/format.ts` (`groupStyle`).

## Surfaces — "glass for chrome, solid-ish for data"
| Class | Background | Blur | Use |
|---|---|---|---|
| `glass-chrome` | ink at 55% | 22px | Sidebar, top bar, drawers, modals, tooltips |
| `glass-panel` | ink at 70% | 14px | Metric cards, form panels, secondary panels |
| `surface-data` | ink at 92% | none | Charts, tables, logs, posteriors, reports |

The `Surface` component takes `level="chrome" | "panel" | "data"`; `Panel` defaults to `panel` and data views pass `level="data"`. A faint static ambient light (slate and brass, very low opacity) sits behind everything so glass has something to refract.

## Typography
- **Newsreader** (serif): page titles, wordmark, hero numbers in metric cards.
- **IBM Plex Sans**: all UI text. Weights 400 and 500 only.
- **IBM Plex Mono**: logs, raw JSON, model names.
- Numbers use the `num` class (tabular, lining figures).
- Scale: display 40px, h1 30px mobile, panel title 15px, body 14–15px, meta 13px, `text-2xs` 11px minimum.
- Sentence case everywhere.

## Spacing, radii, grid
- 4px base; panels pad 20–24px, page gutter 12/24/32px by breakpoint, content max width 1440px.
- Radii encode hierarchy: `panel` 18px, `card` 14px, `control` 10px, pills full.
- Layout grid: 1 column, then 2–3 columns at `xl` (1280px). Breakpoints: `xs` 480, `sm` 640, `md` 768, `lg` 1024 (sidebar appears), `xl` 1280.

## Components (src/components/ui)
Surface, Panel, PageHeader, Button (primary/secondary/ghost/danger), Badge, GroupBadge, SplitBadge, AgentStatusBadge, RunStatusBadge, ServiceBadge, DemoBadge, MetricCard, Tabs (animated indicator), Drawer, Modal, Field/Input/Select/Textarea, DataTable (responsive column hiding), KeyValue, Skeleton, EmptyState, ErrorState, QueryState.

Domain components: TopologyGraph, ExecutionTimeline, AgentDetail, RunPicker (agents); TrendChart, GroupComparisonChart, PosteriorChart, ParetoChart, Heatmap, ScoreBars, UtilizationBars (charts); MarkdownView (report).

## Chart rules
- One hue for magnitude (slate blue); group colours only for groups.
- Recessive grid (`rgba(232,228,218,0.07)`), muted 11px ticks, no vertical grid on time axes.
- `null` is a gap or a hatched cell, never zero. A note under the chart names anything not measured.
- Text uses text colours, never series colours.

## Accessibility
- Visible brass focus ring on every focusable element; skip link to main content.
- Charts carry `role="img"` and an `aria-label`; tables carry captions.
- Status never relies on colour: icon plus text label.
- Contrast on `surface-data`: bone ≈ 14:1, slate blue ≈ 7:1, brass ≈ 8:1, muted ink-400 ≈ 6:1 (calculated, not tool-verified).
