/** The BMG mark drawn as a blueprint: frame, guide and dimension lines, then the bars and the B are stroked in and filled.
 *  Pure SVG + CSS (Intro.css): used by the first-visit intro and by the 3D loaders. `loop` repeats the drawing while waiting. */
const B = 'M35 16h9.5c5 0 8.5 3.2 8.5 7.6 0 2.9-1.5 5-3.8 6.2 3.2 1 5.3 3.6 5.3 7.2 0 5-3.9 8-9.4 8H35zM41 21.5v6h3c2 0 3.2-1.1 3.2-3s-1.2-3-3.2-3zM41 33v8.5h3.6c2.4 0 3.8-1.5 3.8-4.2s-1.4-4.3-3.8-4.3z';
const BARS: [number, number, number][] = [[9.5, 34, 14], [17.5, 26, 22], [25.5, 17, 31]];

export default function BlueprintMark({ size = 120, loop = false, className = '' }: { size?: number; loop?: boolean; className?: string }) {
  return (
    <svg className={`bpm ${loop ? 'bpm-loop' : ''} ${className}`} viewBox="-18 -18 100 100" width={size} height={size} aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="bpm-g" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#b3502a" /><stop offset="1" stopColor="#e8946a" /></linearGradient>
      </defs>
      {/* construction lines running past the frame */}
      <g className="bpm-guide">
        <path pathLength={1} d="M-16 48H80" /><path pathLength={1} d="M-16 16H80" /><path pathLength={1} d="M9.5 -16V80" /><path pathLength={1} d="M53 -16V80" />
      </g>
      {/* dimensions: 64 across the top, 64 down the left */}
      <g className="bpm-dim">
        <path pathLength={1} d="M0 -9H64M0 -12V-6M64 -12V-6" /><path pathLength={1} d="M-9 0V64M-12 0H-6M-12 64H-6" />
        <text x="32" y="-11.5" textAnchor="middle">6400</text><text x="-11.5" y="32" textAnchor="middle" transform="rotate(-90 -11.5 32)">6400</text>
      </g>
      <rect className="bpm-frame" pathLength={1} width="64" height="64" rx="2" />
      {BARS.map(([x, y, h], i) => <rect key={x} className="bpm-bar" style={{ ['--i' as string]: i }} pathLength={1} x={x} y={y} width="5.5" height={h} />)}
      <path className="bpm-b" pathLength={1} fillRule="evenodd" d={B} />
    </svg>
  );
}
