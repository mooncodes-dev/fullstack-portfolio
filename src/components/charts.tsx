import { cn } from "@/components/ui";

export type Point = { label: string; value: number };

export function Sparkline({
  data,
  height = 44,
  color = "var(--brand)",
  fill = true,
  className,
}: {
  data: number[];
  height?: number;
  color?: string;
  fill?: boolean;
  className?: string;
}) {
  if (data.length < 2) return <div style={{ height }} className={className} />;
  const width = 160;
  const max = Math.max(...data, 1);
  const min = Math.min(...data, 0);
  const span = max - min || 1;
  const stepX = width / (data.length - 1);
  const points = data.map((value, index) => {
    const x = index * stepX;
    const y = height - ((value - min) / span) * (height - 6) - 3;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const path = `M ${points.join(" L ")}`;
  const area = `${path} L ${width},${height} L 0,${height} Z`;
  const id = `spark-${Math.abs(data.reduce((sum, v, i) => sum + v * (i + 1), 0))}`;

  return (
    <svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" className={cn("w-full", className)} style={{ height }} aria-hidden>
      {fill ? (
        <>
          <defs>
            <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity="0.22" />
              <stop offset="100%" stopColor={color} stopOpacity="0" />
            </linearGradient>
          </defs>
          <path d={area} fill={`url(#${id})`} />
        </>
      ) : null}
      <path d={path} fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export function LineChart({
  data,
  height = 200,
  valueFormatter = (value: number) => String(value),
  color = "var(--brand)",
  showArea = true,
}: {
  data: Point[];
  height?: number;
  valueFormatter?: (value: number) => string;
  color?: string;
  showArea?: boolean;
}) {
  const width = 720;
  const padding = { top: 14, right: 8, bottom: 26, left: 44 };
  const innerWidth = width - padding.left - padding.right;
  const innerHeight = height - padding.top - padding.bottom;
  const max = Math.max(...data.map((d) => d.value), 1);
  const stepX = data.length > 1 ? innerWidth / (data.length - 1) : innerWidth;

  const points = data.map((point, index) => {
    const x = padding.left + index * stepX;
    const y = padding.top + innerHeight - (point.value / max) * innerHeight;
    return { ...point, x, y };
  });

  const path = points.map((point, index) => `${index === 0 ? "M" : "L"} ${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ");
  const area = `${path} L ${points[points.length - 1]?.x ?? padding.left},${padding.top + innerHeight} L ${padding.left},${padding.top + innerHeight} Z`;
  const gridValues = [0, 0.5, 1].map((ratio) => max * ratio);
  const labelEvery = Math.ceil(data.length / 7);

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full" role="img" aria-label="추이 차트">
      {gridValues.map((value) => {
        const y = padding.top + innerHeight - (value / max) * innerHeight;
        return (
          <g key={value}>
            <line x1={padding.left} x2={width - padding.right} y1={y} y2={y} stroke="var(--line)" strokeDasharray="3 4" strokeWidth="1" />
            <text x={padding.left - 8} y={y + 3.5} textAnchor="end" fontSize="9.5" fill="var(--muted)">
              {valueFormatter(value)}
            </text>
          </g>
        );
      })}
      {showArea ? (
        <>
          <defs>
            <linearGradient id="line-area" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity="0.16" />
              <stop offset="100%" stopColor={color} stopOpacity="0" />
            </linearGradient>
          </defs>
          <path d={area} fill="url(#line-area)" />
        </>
      ) : null}
      <path d={path} fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      {points.map((point) => (
        <circle key={point.label} cx={point.x} cy={point.y} r="2.2" fill="var(--surface)" stroke={color} strokeWidth="1.6">
          <title>{`${point.label}: ${valueFormatter(point.value)}`}</title>
        </circle>
      ))}
      {points.map((point, index) =>
        index % labelEvery === 0 || index === points.length - 1 ? (
          <text key={`label-${point.label}`} x={point.x} y={height - 8} textAnchor="middle" fontSize="9.5" fill="var(--muted)">
            {point.label}
          </text>
        ) : null,
      )}
    </svg>
  );
}

export function BarChart({
  data,
  height = 190,
  valueFormatter = (value: number) => String(value),
  color = "var(--brand)",
  horizontal = false,
}: {
  data: Point[];
  height?: number;
  valueFormatter?: (value: number) => string;
  color?: string;
  horizontal?: boolean;
}) {
  const max = Math.max(...data.map((d) => d.value), 1);

  if (horizontal) {
    return (
      <div className="space-y-2.5">
        {data.map((point) => (
          <div key={point.label} className="flex items-center gap-3">
            <span className="w-24 shrink-0 truncate text-[11.5px] text-[var(--ink-soft)]">{point.label}</span>
            <div className="h-6 flex-1 overflow-hidden rounded-md bg-[var(--surface-2)]">
              <div
                className="flex h-full items-center justify-end rounded-md px-1.5 text-[10px] font-semibold text-white"
                style={{ width: `${Math.max(4, (point.value / max) * 100)}%`, background: color }}
              >
                {point.value / max > 0.22 ? valueFormatter(point.value) : ""}
              </div>
            </div>
            <span className="w-16 shrink-0 text-right text-[11px] tabular-nums text-[var(--muted)]">{valueFormatter(point.value)}</span>
          </div>
        ))}
      </div>
    );
  }

  return (
    <svg viewBox={`0 0 720 ${height}`} className="w-full" role="img" aria-label="막대 차트">
      {data.map((point, index) => {
        const slotWidth = 720 / data.length;
        const barWidth = Math.min(38, slotWidth * 0.52);
        const barHeight = Math.max(2, (point.value / max) * (height - 40));
        const x = index * slotWidth + (slotWidth - barWidth) / 2;
        const y = height - 24 - barHeight;
        return (
          <g key={point.label}>
            <rect x={x} y={y} width={barWidth} height={barHeight} rx="3" fill={color} opacity={index === data.length - 1 ? 1 : 0.82}>
              <title>{`${point.label}: ${valueFormatter(point.value)}`}</title>
            </rect>
            <text x={x + barWidth / 2} y={height - 10} textAnchor="middle" fontSize="9.5" fill="var(--muted)">
              {point.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export function Donut({
  segments,
  size = 140,
  thickness = 14,
  centerLabel,
  centerValue,
}: {
  segments: { label: string; value: number; color: string }[];
  size?: number;
  thickness?: number;
  centerLabel?: string;
  centerValue?: string;
}) {
  const total = segments.reduce((sum, segment) => sum + segment.value, 0) || 1;
  const radius = (size - thickness) / 2;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="flex items-center gap-5">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label="비율 차트">
        <g transform={`rotate(-90 ${size / 2} ${size / 2})`}>
          <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="var(--surface-2)" strokeWidth={thickness} />
          {segments.map((segment) => {
            const length = (segment.value / total) * circumference;
            const dash = `${length} ${circumference - length}`;
            const element = (
              <circle
                key={segment.label}
                cx={size / 2}
                cy={size / 2}
                r={radius}
                fill="none"
                stroke={segment.color}
                strokeWidth={thickness}
                strokeDasharray={dash}
                strokeDashoffset={-offset}
                strokeLinecap="butt"
              >
                <title>{`${segment.label}: ${segment.value}`}</title>
              </circle>
            );
            offset += length;
            return element;
          })}
        </g>
        {centerValue ? (
          <text x="50%" y="47%" textAnchor="middle" fontSize="17" fontWeight="700" fill="var(--ink)">
            {centerValue}
          </text>
        ) : null}
        {centerLabel ? (
          <text x="50%" y="60%" textAnchor="middle" fontSize="9.5" fill="var(--muted)">
            {centerLabel}
          </text>
        ) : null}
      </svg>
      <ul className="space-y-1.5">
        {segments.map((segment) => (
          <li key={segment.label} className="flex items-center gap-2 text-[11.5px] text-[var(--ink-soft)]">
            <span className="h-2 w-2 rounded-sm" style={{ background: segment.color }} />
            <span className="min-w-14">{segment.label}</span>
            <span className="ml-auto tabular-nums text-[var(--muted)]">{Math.round((segment.value / total) * 100)}%</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function HourHeatmap({ data, max }: { data: { hour: number; count: number }[]; max?: number }) {
  const peak = max ?? Math.max(...data.map((d) => d.count), 1);
  return (
    <div className="grid grid-cols-5 gap-1.5 sm:grid-cols-[repeat(15,minmax(0,1fr))]">
      {data.map((entry) => {
        const intensity = entry.count / peak;
        return (
          <div key={entry.hour} className="flex flex-col items-center gap-1">
            <div
              className="h-9 w-full rounded-md border border-[var(--line)]"
              style={{ background: `color-mix(in srgb, var(--brand) ${Math.round(intensity * 78)}%, var(--surface-2))` }}
              title={`${entry.hour}시 · ${entry.count}건`}
            />
            <span className="text-[9.5px] text-[var(--muted)]">{entry.hour}</span>
          </div>
        );
      })}
    </div>
  );
}
