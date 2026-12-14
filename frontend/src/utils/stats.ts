/** Beta density for rendering a posterior from backend-provided alpha/beta. No data is invented here. */
function logGamma(z: number): number {
  const g = 7;
  const c = [0.99999999999980993, 676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61502916214059,
    12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
  if (z < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * z)) - logGamma(1 - z);
  z -= 1;
  let x = c[0];
  for (let i = 1; i < g + 2; i++) x += c[i] / (z + i);
  const t = z + g + 0.5;
  return 0.5 * Math.log(2 * Math.PI) + (z + 0.5) * Math.log(t) - t + Math.log(x);
}

export function betaPdf(x: number, a: number, b: number): number {
  if (x <= 0 || x >= 1) return 0;
  const lnB = logGamma(a) + logGamma(b) - logGamma(a + b);
  return Math.exp((a - 1) * Math.log(x) + (b - 1) * Math.log(1 - x) - lnB);
}

export const betaMean = (a: number, b: number): number => a / (a + b);

export function betaCurve(a: number, b: number, points = 80): Array<{ x: number; density: number }> {
  return Array.from({ length: points + 1 }, (_, i) => {
    const x = i / points;
    return { x: Math.round(x * 1000) / 1000, density: betaPdf(Math.min(Math.max(x, 0.0005), 0.9995), a, b) };
  });
}
