export function NetworkBackground() {
  const nodes = [
    [90, 120], [220, 70], [360, 150], [500, 80], [640, 170], [780, 90],
    [150, 330], [300, 420], [470, 350], [620, 440], [760, 320], [860, 430],
    [70, 520], [230, 600], [420, 540], [590, 620], [730, 540], [880, 620],
  ];

  const links = [
    [0, 1], [1, 2], [2, 3], [3, 4], [4, 5],
    [0, 6], [1, 6], [2, 7], [3, 8], [4, 8], [5, 10],
    [6, 7], [7, 8], [8, 9], [9, 10], [10, 11],
    [6, 12], [7, 13], [8, 14], [9, 15], [10, 16], [11, 17],
    [12, 13], [13, 14], [14, 15], [15, 16], [16, 17],
    [2, 8], [4, 9], [7, 14], [9, 16],
  ];

  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
      <div className="absolute -left-40 top-0 h-[36rem] w-[36rem] rounded-full bg-cyan-500/10 blur-3xl" />
      <div className="absolute -right-40 bottom-0 h-[40rem] w-[40rem] rounded-full bg-blue-600/10 blur-3xl" />
      <svg
        className="absolute inset-0 h-full w-full opacity-70"
        viewBox="0 0 960 700"
        preserveAspectRatio="xMidYMid slice"
      >
        <defs>
          <linearGradient id="lineGradient" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#22d3ee" stopOpacity="0.05" />
            <stop offset="50%" stopColor="#38bdf8" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#818cf8" stopOpacity="0.08" />
          </linearGradient>
          <radialGradient id="nodeGradient">
            <stop offset="0%" stopColor="#67e8f9" stopOpacity="0.9" />
            <stop offset="100%" stopColor="#22d3ee" stopOpacity="0.1" />
          </radialGradient>
        </defs>

        {links.map(([a, b], index) => {
          const [x1, y1] = nodes[a];
          const [x2, y2] = nodes[b];
          return (
            <line
              key={index}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              stroke="url(#lineGradient)"
              strokeWidth="1"
              className="network-line"
              style={{ animationDelay: `${(index % 7) * 0.7}s` }}
            />
          );
        })}

        {nodes.map(([x, y], index) => (
          <g key={index} className="network-node" style={{ animationDelay: `${(index % 6) * 0.45}s` }}>
            <circle cx={x} cy={y} r={index % 4 === 0 ? 9 : 5} fill="url(#nodeGradient)" opacity="0.7" />
            <circle cx={x} cy={y} r={index % 4 === 0 ? 2.4 : 1.6} fill="#e0f7ff" opacity="0.85" />
          </g>
        ))}
      </svg>
      <div className="absolute inset-0 bg-gradient-to-b from-noc-950/20 via-noc-950/40 to-noc-950" />
    </div>
  );
}
