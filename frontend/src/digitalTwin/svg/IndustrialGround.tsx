export function IndustrialGround() {
  return (
    <g>
      <rect width="1320" height="760" fill="#061117" />
      <rect width="1320" height="760" fill="url(#floor-grid)" />
      <path className="service-road" d="M20 675H1300" />
      <path className="service-road lane" d="M20 705H1300" />
      <text className="map-label" x="28" y="42">NORTH PROCESS CORRIDOR</text>
      <text className="map-label" x="28" y="655">EMERGENCY ACCESS ROAD</text>
    </g>
  );
}
