import React from 'react';

const helixPoints = (direction: 1 | -1) =>
  Array.from({ length: 65 }, (_, index) => {
    const y = 18 + index * 9.4;
    const x = 120 + direction * Math.sin((y * Math.PI) / 100) * 54;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');

const rungs = Array.from({ length: 25 }, (_, index) => {
  const y = 28 + index * 24;
  const phase = (y * Math.PI) / 100;
  const offset = Math.sin(phase) * 54;
  return {
    y,
    left: 120 + offset,
    right: 120 - offset,
    opacity: 0.18 + Math.abs(Math.cos(phase)) * 0.28,
  };
});

export const DnaHelixBackground: React.FC = () => (
  <div className="helix-backdrop" aria-hidden="true">
    {[0, 1, 2].map((helix) => (
      <svg
        key={helix}
        className="helix-backdrop__model"
        viewBox="0 0 240 640"
        focusable="false"
      >
        <g className="helix-backdrop__rungs">
          {rungs.map((rung) => (
            <line
              key={rung.y}
              x1={rung.left}
              y1={rung.y}
              x2={rung.right}
              y2={rung.y}
              opacity={rung.opacity}
            />
          ))}
        </g>
        <polyline className="helix-backdrop__strand helix-backdrop__strand--teal" points={helixPoints(1)} />
        <polyline className="helix-backdrop__strand helix-backdrop__strand--violet" points={helixPoints(-1)} />
      </svg>
    ))}
  </div>
);
