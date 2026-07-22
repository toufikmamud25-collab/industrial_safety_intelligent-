export function FireEffect({ x, y, intensity }: { x: number; y: number; intensity: number }) {
  if (intensity < .1) return null;
  return <g className="fire-effect" transform={`translate(${x} ${y}) scale(${.8 + Math.min(intensity, 1)})`}><path className="flame outer" d="M0 44C-24 25-9 3 0-11C2 5 20 11 17 28C26 18 28 8 25-2C46 19 38 47 17 56C5 63-17 57-20 40C-22 30-17 22-12 17C-12 30-8 39 0 44Z" /><path className="flame inner" d="M2 45C-10 34-2 22 5 12C7 23 20 28 13 43C21 37 23 31 21 25C31 38 22 54 9 55C-2 57-11 50-8 40C-5 35-2 33 0 31C-1 37 0 41 2 45Z" /></g>;
}
