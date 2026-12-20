import { useEffect, useState } from "react";
import { BarChart3 } from "lucide-react";
import { COLD_NIGHT_CRITICAL_THRESHOLD_C } from "../../data/weatherDemoData";
import type { HistoricalWeatherRecord } from "../../data/weatherHistoryDemoData";
import { formatMeasurement } from "../../services/weatherAdapters";
import {
  buildNullableLinePath,
  computeSafeTemperatureDomain,
  isFiniteNumber,
} from "../ui/chartHelpers";
import { DashboardCard } from "../ui/DashboardCard";
import { EmptyState } from "../ui/EmptyState";
import { StatusBadge, type BadgeTone } from "../ui/StatusBadge";

export interface WeatherHistoryChartProps {
  records: HistoricalWeatherRecord[];
  dataSourceLabel?: string;
  dataSourceTone?: BadgeTone;
  description?: string;
}

/**
 * Responsive inline SVG historical temperature chart.
 * Primary line: Daily Minimum Temperature (Forest Green #173F35)
 * Secondary line: Daily Maximum Temperature (Amber #DDA65C)
 * Supporting line: Daily Average Temperature (subtle dashed Charcoal)
 * Null measurements are skipped and never coerced to zero.
 */
export function WeatherHistoryChart({
  records,
  dataSourceLabel = "Demo Chart Data",
  dataSourceTone = "neutral",
  description = "Inspect daily minimum, maximum, and average sample temperatures (°C). Hover or click any day for exact values.",
}: WeatherHistoryChartProps) {
  const [selectedIndex, setSelectedIndex] = useState<number>(
    Math.max(0, records.length - 1)
  );

  useEffect(() => {
    setSelectedIndex(Math.max(0, records.length - 1));
  }, [records.length, records[0]?.date]);

  const domain = computeSafeTemperatureDomain(
    records.flatMap((r) => [r.minTempC, r.maxTempC, r.avgTempC])
  );

  if (records.length === 0 || domain === null) {
    return (
      <DashboardCard
        padding="lg"
        title="Historical Temperature Chart"
        description={description}
        action={<StatusBadge tone={dataSourceTone}>{dataSourceLabel}</StatusBadge>}
      >
        <EmptyState
          compact
          icon={<BarChart3 className="h-5 w-5" strokeWidth={1.75} />}
          title="No chart data in selected range"
          description="Adjust or reset the date range filter to display valid historical temperature measurements."
        />
      </DashboardCard>
    );
  }

  const width = 820;
  const height = 270;
  const padLeft = 44;
  const padRight = 24;
  const padTop = 26;
  const padBottom = 42;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const getX = (idx: number) =>
    records.length === 1
      ? padLeft + plotW / 2
      : padLeft + (idx / (records.length - 1)) * plotW;

  const getY = (temp: number) =>
    padTop + ((domain.maxDomain - temp) / domain.span) * plotH;

  const minPath = buildNullableLinePath(
    records.map((r, i) =>
      isFiniteNumber(r.minTempC) ? { x: getX(i), y: getY(r.minTempC) } : null
    )
  );
  const maxPath = buildNullableLinePath(
    records.map((r, i) =>
      isFiniteNumber(r.maxTempC) ? { x: getX(i), y: getY(r.maxTempC) } : null
    )
  );
  const avgPath = buildNullableLinePath(
    records.map((r, i) =>
      isFiniteNumber(r.avgTempC) ? { x: getX(i), y: getY(r.avgTempC) } : null
    )
  );

  const safeIdx = Math.min(selectedIndex, records.length - 1);
  const selected = records[safeIdx];

  const labelInterval =
    records.length <= 7 ? 1 : records.length <= 14 ? 2 : 5;

  const showThresholdLine =
    domain.minDomain <= COLD_NIGHT_CRITICAL_THRESHOLD_C &&
    domain.maxDomain >= COLD_NIGHT_CRITICAL_THRESHOLD_C;
  const thresholdY = getY(COLD_NIGHT_CRITICAL_THRESHOLD_C);

  const selectedStatusTone =
    selected?.status === "Cold Alert"
      ? "amber"
      : selected?.status === "Normal"
        ? "sage"
        : "neutral";

  return (
    <DashboardCard
      padding="lg"
      title="Historical Temperature Chart"
      description={description}
      action={<StatusBadge tone={dataSourceTone}>{dataSourceLabel}</StatusBadge>}
    >
      {/* Legend + Selected Day Readout */}
      <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-4 text-xs font-medium text-shelter-charcoal/80">
          <span className="inline-flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-shelter-forest" aria-hidden="true" />
            Min Temp (Primary)
          </span>
          <span className="inline-flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-shelter-amber" aria-hidden="true" />
            Max Temp
          </span>
          <span className="inline-flex items-center gap-2 text-shelter-charcoal/65">
            <span
              className="inline-block h-0 w-4 border-t-2 border-dashed border-shelter-charcoal/45"
              aria-hidden="true"
            />
            Average
          </span>
        </div>

        {selected && (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 rounded-xl border border-shelter-sage bg-shelter-cream px-3.5 py-2 text-xs">
            <span className="font-bold text-shelter-charcoal">
              {selected.fullDateLabel}
            </span>
            <span className="text-shelter-charcoal/70">
              Min{" "}
              <strong className="font-bold tabular-nums text-shelter-forest">
                {formatMeasurement(selected.minTempC, "°C")}
              </strong>
            </span>
            <span className="text-shelter-charcoal/70">
              Max{" "}
              <strong className="font-bold tabular-nums text-shelter-charcoal">
                {formatMeasurement(selected.maxTempC, "°C")}
              </strong>
            </span>
            <span className="text-shelter-charcoal/70">
              Avg{" "}
              <strong className="font-bold tabular-nums text-shelter-charcoal">
                {formatMeasurement(selected.avgTempC, "°C", 1)}
              </strong>
            </span>
            <StatusBadge tone={selectedStatusTone} size="sm" dot>
              {selected.status}
            </StatusBadge>
          </div>
        )}
      </div>

      {/* Responsive SVG Plot */}
      <div className="w-full overflow-hidden rounded-2xl border border-shelter-sage bg-shelter-cream/40 p-2 sm:p-4">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label="Historical minimum, maximum, and average temperature line chart"
          className="h-auto w-full"
        >
          {/* Horizontal gridlines & Y ticks */}
          {domain.yTicks.map((tick) => {
            const y = getY(tick);
            return (
              <g key={tick}>
                <line
                  x1={padLeft}
                  y1={y}
                  x2={width - padRight}
                  y2={y}
                  stroke="#E7EAE5"
                  strokeWidth="1"
                />
                <text
                  x={padLeft - 10}
                  y={y + 4}
                  textAnchor="end"
                  fontSize="11"
                  fill="#252D2A"
                  opacity="0.65"
                  fontFamily="Plus Jakarta Sans, sans-serif"
                >
                  {tick}&deg;
                </text>
              </g>
            );
          })}

          {/* Cold-Night threshold reference line */}
          {showThresholdLine && (
            <g>
              <line
                x1={padLeft}
                y1={thresholdY}
                x2={width - padRight}
                y2={thresholdY}
                stroke="#173F35"
                strokeOpacity="0.35"
                strokeWidth="1.25"
                strokeDasharray="4 4"
              />
              <text
                x={width - padRight}
                y={thresholdY - 6}
                textAnchor="end"
                fontSize="10"
                fontWeight="600"
                fill="#173F35"
                opacity="0.75"
                fontFamily="Plus Jakarta Sans, sans-serif"
              >
                {COLD_NIGHT_CRITICAL_THRESHOLD_C}&deg;C Cold Alert Threshold
              </text>
            </g>
          )}

          {/* Selected date guide line */}
          {selected && (
            <line
              x1={getX(safeIdx)}
              y1={padTop}
              x2={getX(safeIdx)}
              y2={height - padBottom}
              stroke="#173F35"
              strokeOpacity="0.2"
              strokeWidth="1.5"
              strokeDasharray="3 3"
            />
          )}

          {/* Max temp line (Amber) */}
          {maxPath && (
            <path
              fill="none"
              stroke="#DDA65C"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              d={maxPath}
            />
          )}

          {/* Average temp line (dashed Charcoal) */}
          {avgPath && (
            <path
              fill="none"
              stroke="#252D2A"
              strokeOpacity="0.4"
              strokeWidth="1.5"
              strokeDasharray="4 4"
              strokeLinecap="round"
              strokeLinejoin="round"
              d={avgPath}
            />
          )}

          {/* Min temp line (Primary Forest Green) */}
          {minPath && (
            <path
              fill="none"
              stroke="#173F35"
              strokeWidth="2.75"
              strokeLinecap="round"
              strokeLinejoin="round"
              d={minPath}
            />
          )}

          {/* Interactive points & X labels */}
          {records.map((r, i) => {
            const x = getX(i);
            const isSelected = i === safeIdx;
            const showLabel =
              i === 0 || i === records.length - 1 || i % labelInterval === 0;
            const hitWidth = Math.max(12, plotW / records.length);

            return (
              <g
                key={r.id}
                onMouseEnter={() => setSelectedIndex(i)}
                onClick={() => setSelectedIndex(i)}
                className="cursor-pointer"
              >
                <rect
                  x={x - hitWidth / 2}
                  y={padTop}
                  width={hitWidth}
                  height={plotH + padBottom}
                  fill="transparent"
                />

                {(isSelected || records.length <= 14) && (
                  <>
                    {isFiniteNumber(r.maxTempC) && (
                      <circle
                        cx={x}
                        cy={getY(r.maxTempC)}
                        r={isSelected ? 5.5 : 3.5}
                        fill="#DDA65C"
                        stroke="#FFFFFF"
                        strokeWidth="1.75"
                      />
                    )}
                    {isFiniteNumber(r.minTempC) && (
                      <circle
                        cx={x}
                        cy={getY(r.minTempC)}
                        r={isSelected ? 5.5 : 3.5}
                        fill="#173F35"
                        stroke="#FFFFFF"
                        strokeWidth="1.75"
                      />
                    )}
                  </>
                )}

                {showLabel && (
                  <text
                    x={x}
                    y={height - 14}
                    textAnchor="middle"
                    fontSize="10.5"
                    fontWeight={isSelected ? "700" : "500"}
                    fill={isSelected ? "#173F35" : "#252D2A"}
                    opacity={isSelected ? 1 : 0.6}
                    fontFamily="Plus Jakarta Sans, sans-serif"
                  >
                    {r.shortDateLabel}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>
    </DashboardCard>
  );
}
