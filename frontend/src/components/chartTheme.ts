// Chart tokens (dataviz reference palette, light mode). One series = slot 1 blue.
export const chart = {
  series1: "#257de0",
  series1Soft: "#cce3fd",
  grid: "#e7e7e7",
  axis: "#c2c2c2",
  textSecondary: "#666666",
  textPrimary: "#191919",
  good: "#006c10",
  critical: "#dc3c3d",
};

export const axisProps = {
  tick: { fill: chart.textSecondary, fontSize: 12 },
  tickLine: false,
  axisLine: { stroke: chart.axis },
} as const;
