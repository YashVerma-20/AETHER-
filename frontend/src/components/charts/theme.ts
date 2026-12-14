/** Chart chrome tokens (canvas/SVG cannot read CSS variables reliably). */
export const chartTheme = {
  grid: 'rgba(232,228,218,0.07)',
  axis: 'rgba(232,228,218,0.22)',
  tick: '#8D939E',
  font: '"IBM Plex Sans", system-ui, sans-serif',
  tooltipBg: 'rgba(11,14,19,0.96)',
} as const;

export const axisProps = {
  stroke: chartTheme.axis,
  tick: { fill: chartTheme.tick, fontSize: 11, fontFamily: chartTheme.font },
  tickLine: false,
} as const;
