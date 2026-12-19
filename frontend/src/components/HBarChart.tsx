import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { axisProps, chart } from "./chartTheme";
import { TooltipBox } from "./ChartTooltip";

interface Props<T> {
  data: T[];
  labelKey: keyof T & string;
  valueKey: keyof T & string;
  formatValue: (v: number) => string;
  tooltipRows?: (d: T) => { label: string; value: string }[];
  labelWidth?: number;
}

/** Ranked horizontal bars, one series, value labels at the bar end. */
export default function HBarChart<T extends Record<string, unknown>>({
  data,
  labelKey,
  valueKey,
  formatValue,
  tooltipRows,
  labelWidth = 130,
}: Props<T>) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} layout="vertical" margin={{ top: 0, right: 72, bottom: 0, left: 0 }} barCategoryGap={6}>
        <CartesianGrid horizontal={false} stroke={chart.grid} />
        <XAxis type="number" {...axisProps} tickFormatter={(v) => formatValue(v as number)} />
        <YAxis type="category" dataKey={labelKey as string} width={labelWidth} {...axisProps} axisLine={false} interval={0} tick={{ ...axisProps.tick, width: labelWidth - 8 } as never} />
        <Tooltip
          cursor={{ fill: "rgba(37,125,224,0.06)" }}
          content={({ active, payload }) => {
            if (!active || !payload?.length) return null;
            const d = payload[0].payload as T;
            return (
              <TooltipBox
                title={String(d[labelKey])}
                rows={tooltipRows ? tooltipRows(d) : [{ label: "Value", value: formatValue(d[valueKey] as number) }]}
              />
            );
          }}
        />
        <Bar
          dataKey={valueKey as string}
          isAnimationActive={false}
          fill={chart.series1}
          radius={[0, 4, 4, 0]}
          maxBarSize={18}
          label={{ position: "right", fill: chart.textSecondary, fontSize: 11, formatter: (v: unknown) => formatValue(Number(v)) }}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}
