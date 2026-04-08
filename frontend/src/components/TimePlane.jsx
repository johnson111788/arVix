import { useMemo } from 'react';
import * as THREE from 'three';
import { ContourBlob } from './ContourBlob';

/**
 * A single time plane: renders all cluster blobs for one time period at a given Z position.
 * Also draws a semi-transparent grid/background plane and period label.
 */
export function TimePlane({ bucketData, zPosition, clusterLevel, opacity = 1.0 }) {
  const { period, clusters } = bucketData;
  const levelClusters = clusters[clusterLevel] || [];

  // Max paper_count across clusters in this plane for label sizing
  const maxPaperCount = useMemo(() => {
    return Math.max(1, ...levelClusters.map(c => c.paper_count || 1));
  }, [levelClusters]);

  const planeLabel = useMemo(() => {
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    canvas.width = 512;
    canvas.height = 96;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.font = '400 42px "Instrument Serif", serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = 'rgba(60, 55, 50, 0.5)';
    ctx.fillText(period, 256, 48);

    const tex = new THREE.CanvasTexture(canvas);
    tex.needsUpdate = true;
    return tex;
  }, [period]);

  return (
    <group>
      {/* Semi-transparent background plane (16:10 ratio) */}
      <mesh position={[0, 0, zPosition]} rotation={[0, 0, 0]}>
        <planeGeometry args={[34, 21]} />
        <meshBasicMaterial
          color="#e8e4de"
          transparent
          opacity={0.06 * opacity}
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>

      {/* Grid lines on the plane */}
      <GridLines zPosition={zPosition} opacity={opacity} />

      {/* Period label at edge of plane */}
      <sprite position={[-15, -9, zPosition + 0.1]} scale={[5, 1.0, 1]}>
        <spriteMaterial map={planeLabel} transparent depthWrite={false} />
      </sprite>

      {/* Cluster blobs */}
      {levelClusters.map((cluster) => (
        <ContourBlob
          key={`${clusterLevel}-${cluster.id}`}
          cluster={cluster}
          zPosition={zPosition}
          opacity={opacity}
          showLabel={true}
          maxPaperCount={maxPaperCount}
        />
      ))}
    </group>
  );
}

function GridLines({ zPosition, opacity }) {
  const lines = useMemo(() => {
    const points = [];
    const extentX = 17;
    const extentY = 10.5;
    const step = 4;

    for (let y = -extentY; y <= extentY; y += step) {
      points.push(-extentX, y, zPosition, extentX, y, zPosition);
    }
    for (let x = -extentX; x <= extentX; x += step) {
      points.push(x, -extentY, zPosition, x, extentY, zPosition);
    }

    return new Float32Array(points);
  }, [zPosition]);

  return (
    <lineSegments>
      <bufferGeometry>
        <bufferAttribute
          attach="attributes-position"
          count={lines.length / 3}
          array={lines}
          itemSize={3}
        />
      </bufferGeometry>
      <lineBasicMaterial color="#999988" transparent opacity={0.08 * opacity} />
    </lineSegments>
  );
}
