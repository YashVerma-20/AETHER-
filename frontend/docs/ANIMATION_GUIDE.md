# AETHER animation guide

All tokens are in `src/animations/motion.ts`. Every component imports from there; no ad-hoc timings.

## Tokens
| Token | Value | Use |
|---|---|---|
| `duration.instant` | 120 ms | press feedback |
| `duration.fast` | 180 ms | fades, hover, exits |
| `duration.base` | 260 ms | page enter, card rise, modal |
| `duration.slow` | 420 ms | drawers, mobile nav |
| `duration.chart` | 900 ms | chart draw-in |
| `ease.out` | `[0.22, 1, 0.36, 1]` | entrances |
| `ease.inOut` | `[0.65, 0, 0.35, 1]` | slides out |
| `spring` | stiffness 380, damping 34 | layout indicators |

## Catalogue
| Animation | Trigger | Behaviour | Where |
|---|---|---|---|
| Page transition | route change | fade + 8px rise in, fade out | `AppShell` |
| Sidebar collapse | toggle button | width 256 ↔ 76px, labels fade | `Sidebar` |
| Active nav indicator | navigation | shared-layout spring between items | `Sidebar` (`layoutId`) |
| Collapsed tooltips | hover / keyboard focus | 150ms fade | `Sidebar` |
| Mobile navigation | menu button | slides in from left with scrim | `Sidebar` |
| Drawer | open detail | slides in from right, Esc closes | `Drawer` |
| Modal | confirm action | scale 0.97 → 1 with fade | `Modal` |
| Tab indicator | tab change | shared-layout spring | `Tabs` |
| Staggered entrance | page mount | 50ms stagger on metric rows | `staggerContainer` |
| Section reveal | scroll into view, once | 10px rise | `Panel` (`revealProps`) |
| Card lift | hover | 2px rise | `Surface interactive`, condition cards |
| Button press | pointer down | scale 0.97 | `Button` |
| Chart draw-in | mount / data change | Recharts native animation, 700–900ms | charts |
| Bar fills | scroll into view | width from 0 | utilisation, rubric, timeline |
| Topology edges | run loaded | edges draw in sequence (`pathLength`) | `TopologyGraph` |
| Active agent pulse | step status `running` | soft brass ring | `TopologyGraph` |
| Live handoff | next step `running` after a completed one | flowing dashed edge | `TopologyGraph` |
| Waiting indicator | execute pending | indeterminate bar | Task studio |
| Skeletons | query loading | pulse | `Skeleton` |

## Truthfulness rules
1. Agent states come only from data. The pulse and flowing edge render only when the backend reports `running`.
2. Because execution is synchronous, no replay or fake progress plays during a run. The waiting bar says so in words.
3. Edges draw in when a recorded run is shown; this reveals recorded structure, not live activity.
4. When streaming events exist, feed them into the run object; the same components animate the real transitions.

## Reduced motion
- `<MotionConfig reducedMotion="user">` wraps the app, so Framer Motion drops transforms when the OS asks.
- `TopologyGraph` checks `useReducedMotion()` and removes the pulse, flowing edge and draw-in.
- A CSS media query shortens all CSS animations and disables smooth scrolling.
- State is always also shown as text, so nothing is lost without motion.

## Infinite animations
Only three loop, and only while relevant: the running-agent pulse, the live-handoff dash, and the waiting bar.
