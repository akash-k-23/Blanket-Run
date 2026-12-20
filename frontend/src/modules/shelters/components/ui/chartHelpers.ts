/**
 * Shared null-safe math & SVG path helpers for inline weather trend charts.
 * Ensures missing measurements are skipped cleanly and never coerced to zero.
 */

export interface ChartPoint {
  x: number;
  y: number;
}

export function isFiniteNumber(
  value: number | null | undefined
): value is number {
  return value !== null && value !== undefined && Number.isFinite(value);
}

export interface SafeDomain {
  minDomain: number;
  maxDomain: number;
  span: number;
  yTicks: number[];
}

export function computeSafeTemperatureDomain(
  values: Array<number | null | undefined>,
  options?: { step?: number; padding?: number }
): SafeDomain | null {
  const valid = values.filter(isFiniteNumber);
  if (valid.length === 0) return null;

  const step = options?.step ?? 5;
  const padding = options?.padding ?? 2;
  const rawMin = Math.min(...valid);
  const rawMax = Math.max(...valid);

  const minDomain = Math.floor((rawMin - padding) / step) * step;
  const maxDomain = Math.ceil((rawMax + padding) / step) * step;
  const adjustedMax = maxDomain <= minDomain ? minDomain + step : maxDomain;
  const span = adjustedMax - minDomain;

  const yTicks: number[] = [];
  for (let tick = minDomain; tick <= adjustedMax; tick += step) {
    yTicks.push(tick);
  }

  return { minDomain, maxDomain: adjustedMax, span, yTicks };
}

/**
 * Build an SVG path string across contiguous non-null points.
 * Null gaps emit a new `M` sub-path so missing values never bridge or drop to zero.
 */
export function buildNullableLinePath(points: Array<ChartPoint | null>): string {
  let path = "";
  let inSegment = false;

  for (const pt of points) {
    if (!pt || !Number.isFinite(pt.x) || !Number.isFinite(pt.y)) {
      inSegment = false;
      continue;
    }
    path += inSegment ? ` L ${pt.x} ${pt.y}` : `M ${pt.x} ${pt.y}`;
    inSegment = true;
  }

  return path.trim();
}
