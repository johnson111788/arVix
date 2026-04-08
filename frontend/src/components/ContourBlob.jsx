import { useMemo } from 'react';
import * as THREE from 'three';

/**
 * Renders a single cluster contour blob on a time plane.
 * Label size scales with paper_count.
 */
export function ContourBlob({ cluster, zPosition, opacity = 0.7, showLabel = true, maxPaperCount = 1 }) {
  const { contour, center, color, label, paper_count = 1 } = cluster;

  const shape = useMemo(() => {
    if (!contour || contour.length === 0) return null;
    const path = contour[0];
    if (!path || path.length < 3) return null;
    const s = new THREE.Shape();
    s.moveTo(path[0][0], path[0][1]);
    for (let i = 1; i < path.length; i++) {
      s.lineTo(path[i][0], path[i][1]);
    }
    s.closePath();
    return s;
  }, [contour]);

  const outlinePoints = useMemo(() => {
    if (!contour || contour.length === 0) return null;
    const path = contour[0];
    if (!path || path.length < 3) return null;
    return path.map(([x, y]) => new THREE.Vector3(x, y, zPosition + 0.01));
  }, [contour, zPosition]);

  const parsedColor = useMemo(() => {
    const c = new THREE.Color();
    c.setStyle(color);
    return c;
  }, [color]);

  const outlineColor = useMemo(() => {
    const c = new THREE.Color();
    c.setStyle(color);
    c.multiplyScalar(0.7);
    return c;
  }, [color]);

  // Scale: sqrt so big clusters don't dwarf small ones
  // Range: 0.4x to 1.5x
  const sizeRatio = useMemo(() => {
    const normalized = paper_count / Math.max(maxPaperCount, 1);
    return 0.4 + Math.sqrt(normalized) * 1.1;
  }, [paper_count, maxPaperCount]);

  if (!shape) return null;

  return (
    <group>
      {/* Filled contour shape */}
      <mesh position={[0, 0, zPosition]}>
        <shapeGeometry args={[shape]} />
        <meshBasicMaterial
          color={parsedColor}
          transparent
          opacity={opacity * 0.35}
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>

      {/* Contour outline */}
      {outlinePoints && (
        <line>
          <bufferGeometry>
            <bufferAttribute
              attach="attributes-position"
              count={outlinePoints.length}
              array={new Float32Array(outlinePoints.flatMap(p => [p.x, p.y, p.z]))}
              itemSize={3}
            />
          </bufferGeometry>
          <lineBasicMaterial color={outlineColor} transparent opacity={opacity * 0.6} />
        </line>
      )}

      {/* Label */}
      {showLabel && (
        <LabelSprite
          text={label}
          position={[center[0], center[1], zPosition + 0.05]}
          sizeRatio={sizeRatio}
        />
      )}
    </group>
  );
}

/**
 * Text label as a canvas texture sprite.
 * Canvas width adapts to text length to prevent clipping.
 */
function LabelSprite({ text, position, sizeRatio = 1 }) {
  const { texture, aspect } = useMemo(() => {
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');

    const fontSize = Math.round(28 * sizeRatio);
    ctx.font = `600 ${fontSize}px "DM Sans", sans-serif`;
    const measured = ctx.measureText(text);
    // Canvas width: text width + padding, minimum 256
    const canvasWidth = Math.max(256, Math.ceil(measured.width) + 40);
    const canvasHeight = 48;

    canvas.width = canvasWidth;
    canvas.height = canvasHeight;

    // Must re-set font after resizing canvas
    ctx.font = `600 ${fontSize}px "DM Sans", sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = 'rgba(40, 35, 30, 0.8)';
    ctx.fillText(text, canvasWidth / 2, canvasHeight / 2);

    const tex = new THREE.CanvasTexture(canvas);
    tex.needsUpdate = true;
    return { texture: tex, aspect: canvasWidth / canvasHeight };
  }, [text, sizeRatio]);

  const spriteHeight = 0.5 * sizeRatio;
  const spriteWidth = spriteHeight * aspect;

  return (
    <sprite position={position} scale={[spriteWidth, spriteHeight, 1]}>
      <spriteMaterial map={texture} transparent depthWrite={false} />
    </sprite>
  );
}
