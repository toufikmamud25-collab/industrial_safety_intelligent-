export function SvgDefs() {
  return (
    <defs>
      <pattern id="floor-grid" width="40" height="40" patternUnits="userSpaceOnUse">
        <path d="M40 0H0V40" fill="none" stroke="#15313b" strokeWidth="1" />
      </pattern>
      <linearGradient id="steel" x1="0" x2="1">
        <stop offset="0" stopColor="#102c37" /><stop offset=".5" stopColor="#244b58" /><stop offset="1" stopColor="#0b232d" />
      </linearGradient>
      <linearGradient id="glass" x1="0" x2="0" y1="0" y2="1">
        <stop offset="0" stopColor="#183847" stopOpacity=".95" /><stop offset="1" stopColor="#08171e" stopOpacity=".95" />
      </linearGradient>
      <filter id="soft-glow" x="-100%" y="-100%" width="300%" height="300%">
        <feGaussianBlur stdDeviation="5" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
      </filter>
      <filter id="smoke-blur"><feGaussianBlur stdDeviation="3" /></filter>
      <marker id="flow-arrow" markerWidth="8" markerHeight="8" refX="4" refY="4" orient="auto">
        <path d="M0 0L8 4L0 8Z" fill="#42d5ff" />
      </marker>
    </defs>
  );
}
