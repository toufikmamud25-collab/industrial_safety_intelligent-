export function SmokeEffect({ x, y, level }: { x: number; y: number; level: number }) {
  if (level < .05) return null;
  return <g className="smoke-effect" transform={`translate(${x} ${y})`} opacity={Math.min(.8, .2 + level * .6)}>{[0,1,2,3].map(i => <circle key={i} className={`smoke-puff p${i}`} cx={i*13-18} cy={-i*12} r={18+i*3} />)}</g>;
}
