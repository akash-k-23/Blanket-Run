import { useState } from "react";
import { BarChart3 } from "lucide-react";
import {
  COLD_NIGHT_CRITICAL_THRESHOLD_C,
  type DemoForecastDay,
} from "../../data/weatherDemoData";
import { formatMeasurement } from "../../services/weatherAdapters";
import {
  buildNullableLinePath,
  computeSafeTemperatureDomain,
  isFiniteNumber,
} from "../ui/chartHelpers";
import { DashboardCard } from "../ui/DashboardCard";
import { EmptyState } from "../ui/EmptyState";
import { StatusBadge, type BadgeTone } from "../ui/StatusBadge";

export interface TemperatureTrendChartProps {
  days: DemoForecastDay[];
  dataSourceLabel?: string;
  dataSourceTone?: BadgeTone;
  description?: string;
}

/**
 * Clean, responsive, zero-dependency SVG line chart showing 7-day
 * Maximum (Amber #DDA65C) and Minimum (Forest Green #173F35) temperatures
 * plus a configurable Cold-Night threshold guide line.
 * Null measurements are skipped and never coerced to zero.
 */
export function TemperatureTrendChart({
  days,
  dataSourceLabel = "Sample Chart Data",
  dataSourceTone = "neutral",
  description = `Daily minimum and maximum sample temperatures (°C) with the ${COLD_NIGHT_CRITICAL_THRESHOLD_C}°C Cold-Night guide.`,
}: TemperatureTrendChartProps) {
  const [activeIndex, setActiveIndex] = useState<number>(0);

  const domain = computeSafeTemperatureDomain(
    days.flatMap((d) => [d.minTempC, d.maxTempC])
  );

  if (days.length === 0 || domain === null) {
    return (
      <DashboardCard
        padding="lg"
        title="Seven-Day Temperature Trend"
        description={description}
        action={<StatusBadge tone={dataSourceTone}>{dataSourceLabel}</StatusBadge>}
      >
        <EmptyState
          compact
          icon={<BarChart3 className="h-5 w-5" strokeWidth={1.75} />}
          title="No temperature readings available"
          description="Forecast temperature trend lines will appear once valid measurements are available."
        />
      </DashboardCard>
    );
  }

  const width = 760;
  const height = 240;
  const padLeft = 44;
  const padRight = 24;
  const padTop = 24;
  const padBottom = 38;

  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const getX = (index: number) =>
    days.length <= 1
      ? padLeft + plotW / 2
      : padLeft + (index / (days.length - 1)) * plotW;

  const getY = (temp: number) =>
    padTop + ((domain.maxDomain - temp) / domain.span) * plotH;

  const maxPoints = days.map((d, i) =>
    isFiniteNumber(d.maxTempC) ? { x: getX(i), y: getY(d.maxTempC) } : null
  );
  const minPoints = days.map((d, i) =>
    isFiniteNumber(d.minTempC) ? { x: getX(i), y: getY(d.minTempC) } : null
  );

  const maxPath = buildNullableLinePath(maxPoints);
  const minPath = buildNullableLinePath(minPoints);

  const hasCompleteBand = days.every(
    (d) => isFiniteNumber(d.maxTempC) && isFiniteNumber(d.minTempC)
  );
  const bandPolygon = hasCompleteBand
    ? [
        ...days.map((d, i) => `${getX(i)},${getY(d.maxTempC as number)}`),
        ...[...days].reverse().map((d, i) => {
          const idx = days.length - 1 - i;
          return `${getX(idx)},${getY(d.minTempC as number)}`;
        }),
      ].join(" ")
    : null;

  const safeActiveIndex = Math.min(activeIndex, days.length - 1);
  const activeDay = days[safeActiveIndex];
  const showThreshold =
    domain.minDomain <= COLD_NIGHT_CRITICAL_THRESHOLD_C &&
    domain.maxDomain >= COLD_NIGHT_CRITICAL_THRESHOLD_C;
  const thresholdY = getY(COLD_NIGHT_CRITICAL_THRESHOLD_C);

  return (
    <DashboardCard
      padding="lg"
      title="Seven-Day Temperature Trend"
      description={description}
      action={<StatusBadge tone={dataSourceTone}>{dataSourceLabel}</StatusBadge>}
    >
      {/* Legend + active day summary */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-4 text-xs font-medium text-shelter-charcoal/80">
          <span className="inline-flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 rounded-full bg-shelter-amber"
              aria-hidden="true"
            />
            Maximum Temp
          </span>
          <span className="inline-flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 rounded-full bg-shelter-forest"
              aria-hidden="true"
            />
            Minimum Temp
          </span>
          <span className="inline-flex items-center gap-2 text-shelter-charcoal/60">
            <span
              className="inline-block h-0 w-4 border-t border-dashed border-shelter-charcoal/40"
              aria-hidden="true"
            />
            {COLD_NIGHT_CRITICAL_THRESHOLD_C}&deg;C Cold-Night Mark
          </span>
        </div>

        {activeDay && (
          <div className="inline-flex items-center gap-3 rounded-xl border border-shelter-sage bg-shelter-cream px-3 py-1.5 text-xs">
            <span className="font-bold text-shelter-charcoal">
              {activeDay.day} ({activeDay.dateLabel})
            </span>
            <span className="text-shelter-charcoal/70">
              High{" "}
              <strong className="font-bold text-shelter-charcoal">
                {formatMeasurement(activeDay.maxTempC, "°C")}
              </strong>
            </span>
            <span className="text-shelter-charcoal/70">
              Low{" "}
              <strong className="font-bold text-shelter-forest">
                {formatMeasurement(activeDay.minTempC, "°C")}
              </strong>
            </span>
          </div>
        )}
      </div>

      {/* Responsive SVG chart */}
      <div className="w-full overflow-hidden rounded-2xl border border-shelter-sage bg-shelter-cream/40 p-2 sm:p-4">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label="Seven-day minimum and maximum temperature trend chart"
          className="h-auto w-full"
        >
          {/* Horizontal gridlines & Y-axis labels */}
          {domain.yTicks.map((tick) => {
            const y = getY(tick);
            const isThreshold = tick === COLD_NIGHT_CRITICAL_THRESHOLD_C;
            return (
              <g key={tick}>
                <line
                  x1={padLeft}
                  y1={y}
                  x2={width - padRight}
                  y2={y}
                  stroke={isThreshold ? "#252D2A" : "#E7EAE5"}
                  strokeOpacity={isThreshold ? 0.3 : 1}
                  strokeWidth={isThreshold ? 1.25 : 1}
                  strokeDasharray={isThreshold ? "5 5" : undefined}
                />
                <text
                  x={padLeft - 10}
                  y={y + 4}
                  textAnchor="end"
                  fontSize="11"
                  fill="#252D2A"
                  opacity="0.6"
                  fontFamily="Plus Jakarta Sans, sans-serif"
                >
                  {tick}&deg;
                </text>
              </g>
            );
          })}

          {/* Label on threshold line */}
          {showThreshold && (
            <text
              x={width - padRight}
              y={thresholdY - 6}
              textAnchor="end"
              fontSize="10"
              fontWeight="600"
              fill="#173F35"
              opacity="0.7"
              fontFamily="Plus Jakarta Sans, sans-serif"
            >
              Cold-Night {COLD_NIGHT_CRITICAL_THRESHOLD_C}&deg;C
            </text>
          )}

          {/* Soft temperature range band (only when every day has min & max) */}
          {bandPolygon && (
            <polygon points={bandPolygon} fill="#DDA65C" fillOpacity="0.14" />
          )}

          {/* Active vertical hover guide */}
          {activeDay && (
            <line
              x1={getX(safeActiveIndex)}
              y1={padTop}
              x2={getX(safeActiveIndex)}
              y2={height - padBottom}
              stroke="#173F35"
              strokeOpacity="0.18"
              strokeWidth="1.5"
              strokeDasharray="3 3"
            />
          )}

          {/* Maximum temperature line (Amber) */}
          {maxPath && (
            <path
              fill="none"
              stroke="#DDA65C"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
              d={maxPath}
            />
          )}

          {/* Minimum temperature line (Forest Green) */}
          {minPath && (
            <path
              fill="none"
              stroke="#173F35"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
              d={minPath}
            />
          )}

          {/* Data points & interactive columns */}
          {days.map((d, i) => {
            const x = getX(i);
            const isActive = i === safeActiveIndex;
            return (
              <g
                key={d.id}
                onMouseEnter={() => setActiveIndex(i)}
                onClick={() => setActiveIndex(i)}
                className="cursor-pointer"
              >
                <rect
                  x={x - plotW / (days.length * 2)}
                  y={padTop}
                  width={plotW / days.length}
                  height={plotH + padBottom}
                  fill="transparent"
                />

                {isFiniteNumber(d.maxTempC) && (
                  <circle
                    cx={x}
                    cy={getY(d.maxTempC)}
                    r={isActive ? 6 : 4.5}
                    fill="#DDA65C"
                    stroke="#FFFFFF"
                    strokeWidth="2"
                  />
                )}

                {isFiniteNumber(d.minTempC) && (
                  <circle
                    cx={x}
                    cy={getY(d.minTempC)}
                    r={isActive ? 6 : 4.5}
                    fill="#173F35"
                    stroke="#FFFFFF"
                    strokeWidth="2"
                  />
                )}

                <text
                  x={x}
                  y={height - 12}
                  textAnchor="middle"
                  fontSize="11.5"
                  fontWeight={isActive ? "700" : "500"}
                  fill={isActive ? "#173F35" : "#252D2A"}
                  opacity={isActive ? 1 : 0.65}
                  fontFamily="Plus Jakarta Sans, sans-serif"
                >
                  {d.day}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </DashboardCard>
  );
}
