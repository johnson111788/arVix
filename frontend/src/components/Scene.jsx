import { useRef, useState, useCallback, useEffect, useMemo } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import { TimePlane } from './TimePlane';

const GRANULARITY_ORDER = ['all', 'yearly', 'quarterly', 'monthly', 'weekly'];
const CLUSTER_LEVEL_ORDER = ['L0', 'L1', 'L2'];
const CLUSTER_LEVEL_LABELS = { L0: 'coarse', L1: 'medium', L2: 'fine' };
const PLANE_SPACING = 6;

export function ArVixScene({ mockData }) {
  const [granularityIndex, setGranularityIndex] = useState(0); // start at "all"
  const [clusterLevelIndex, setClusterLevelIndex] = useState(1); // start at medium
  const [maxPlanes, setMaxPlanes] = useState(6);
  const [windowOffset, setWindowOffset] = useState(0); // 0 = most recent
  const granularity = GRANULARITY_ORDER[granularityIndex];
  const clusterLevel = CLUSTER_LEVEL_ORDER[clusterLevelIndex];

  const handleGranularityChange = useCallback((delta) => {
    setGranularityIndex((prev) =>
      Math.max(0, Math.min(GRANULARITY_ORDER.length - 1, prev + delta))
    );
    setWindowOffset(0); // reset window when changing granularity
  }, []);

  const handleClusterLevelChange = useCallback((delta) => {
    setClusterLevelIndex((prev) =>
      Math.max(0, Math.min(CLUSTER_LEVEL_ORDER.length - 1, prev + delta))
    );
  }, []);

  // All available periods for current granularity
  const allPeriods = useMemo(() => {
    const granData = mockData.data[granularity];
    if (!granData) return [];
    return Object.keys(granData).sort();
  }, [mockData, granularity]);

  // Apply windowing: show maxPlanes periods, offset from most recent
  const visiblePeriods = useMemo(() => {
    if (allPeriods.length <= maxPlanes) return allPeriods;
    const end = allPeriods.length - windowOffset;
    const start = Math.max(0, end - maxPlanes);
    return allPeriods.slice(start, end);
  }, [allPeriods, maxPlanes, windowOffset]);

  const maxWindowOffset = useMemo(() => {
    return Math.max(0, allPeriods.length - maxPlanes);
  }, [allPeriods, maxPlanes]);

  // Time range display
  const timeRange = useMemo(() => {
    if (visiblePeriods.length === 0) return { start: '', end: '' };
    return {
      start: visiblePeriods[0],
      end: visiblePeriods[visiblePeriods.length - 1],
    };
  }, [visiblePeriods]);

  return (
    <div style={{ width: '100vw', height: '100vh', background: '#FDFBF7' }}>
      <Canvas
        camera={{
          position: [0, 0, 20],  // top-down view
          fov: 60,
          near: 0.1,
          far: 500,
          up: [0, 1, 0],
        }}
        gl={{ antialias: true, alpha: false }}
        onCreated={({ gl }) => {
          gl.setClearColor('#FDFBF7');
        }}
      >
        <ambientLight intensity={0.5} />
        <SceneContent
          mockData={mockData}
          granularity={granularity}
          clusterLevel={clusterLevel}
          visiblePeriods={visiblePeriods}
          onGranularityChange={handleGranularityChange}
          onClusterLevelChange={handleClusterLevelChange}
        />
      </Canvas>

      <HUD
        granularity={granularity}
        clusterLevel={clusterLevel}
        timeRange={timeRange}
      />

      <SettingsPanel
        maxPlanes={maxPlanes}
        onMaxPlanesChange={setMaxPlanes}
        windowOffset={windowOffset}
        onWindowOffsetChange={setWindowOffset}
        maxWindowOffset={maxWindowOffset}
        totalPeriods={allPeriods.length}
        granularity={granularity}
      />
    </div>
  );
}

function SceneContent({ mockData, granularity, clusterLevel, visiblePeriods, onGranularityChange, onClusterLevelChange }) {
  const controlsRef = useRef();
  const eKeyDown = useRef(false);

  useEffect(() => {
    const onDown = (e) => { if (e.key === 'e' || e.key === 'E') eKeyDown.current = true; };
    const onUp = (e) => { if (e.key === 'e' || e.key === 'E') eKeyDown.current = false; };
    window.addEventListener('keydown', onDown);
    window.addEventListener('keyup', onUp);
    return () => {
      window.removeEventListener('keydown', onDown);
      window.removeEventListener('keyup', onUp);
    };
  }, []);

  // Build visible buckets: newest at Z=0, older going to -Z (away from camera)
  const buckets = useMemo(() => {
    const granData = mockData.data[granularity];
    if (!granData) return [];
    const total = visiblePeriods.length;
    return visiblePeriods.map((period, index) => ({
      key: period,
      data: granData[period],
      // Newest (last in sorted order) at Z=0, oldest at most negative Z
      zPosition: (index - (total - 1)) * PLANE_SPACING,
    })).filter(b => b.data);
  }, [mockData, granularity, visiblePeriods]);

  // OrbitControls target: center of the visible planes
  const centerZ = useMemo(() => {
    if (buckets.length <= 1) return 0;
    const minZ = buckets[0].zPosition;
    return minZ / 2; // midpoint between 0 and most negative
  }, [buckets]);

  useEffect(() => {
    if (controlsRef.current) {
      controlsRef.current.target.set(0, 0, centerZ);
    }
  }, [centerZ]);

  // Ctrl+wheel = time granularity, E+wheel = cluster granularity
  useEffect(() => {
    const handleWheel = (e) => {
      if (e.ctrlKey || e.metaKey) {
        e.preventDefault();
        e.stopPropagation();
        onGranularityChange(e.deltaY > 0 ? 1 : -1);
      } else if (eKeyDown.current) {
        e.preventDefault();
        e.stopPropagation();
        onClusterLevelChange(e.deltaY > 0 ? 1 : -1);
      }
    };

    const canvas = document.querySelector('canvas');
    if (canvas) {
      canvas.addEventListener('wheel', handleWheel, { passive: false });
      return () => canvas.removeEventListener('wheel', handleWheel);
    }
  }, [onGranularityChange, onClusterLevelChange]);

  return (
    <>
      <OrbitControls
        ref={controlsRef}
        enableDamping
        dampingFactor={0.1}
        rotateSpeed={0.5}
        zoomSpeed={0.8}
        minDistance={3}
        maxDistance={150}
      />

      {buckets.map(({ key, data, zPosition }) => (
        <TimePlane
          key={`${granularity}-${key}`}
          bucketData={data}
          zPosition={zPosition}
          clusterLevel={clusterLevel}
        />
      ))}
    </>
  );
}

function HUD({ granularity, clusterLevel, timeRange }) {
  return (
    <div style={{
      position: 'absolute',
      top: 24,
      left: 24,
      color: 'rgba(60,55,50,0.7)',
      fontFamily: '"DM Sans", sans-serif',
      fontSize: 13,
      pointerEvents: 'none',
      userSelect: 'none',
    }}>
      <div style={{
        fontFamily: '"Instrument Serif", serif',
        fontSize: 28,
        fontWeight: 400,
        marginBottom: 10,
        color: 'rgba(40,35,30,0.85)',
      }}>
        arVix
      </div>
      <div style={{ marginBottom: 4 }}>
        Time: <span style={{ color: '#4a6fa5', fontWeight: 600 }}>{granularity}</span>
        {granularity !== 'all' && timeRange.start && (
          <span style={{ opacity: 0.6, marginLeft: 8 }}>
            {timeRange.start} — {timeRange.end}
          </span>
        )}
      </div>
      <div style={{ marginBottom: 4 }}>
        Detail: <span style={{ color: '#4a6fa5', fontWeight: 600 }}>{CLUSTER_LEVEL_LABELS[clusterLevel]}</span>
      </div>
      <div style={{ fontSize: 11, opacity: 0.45, marginTop: 14, lineHeight: 1.7 }}>
        Scroll — zoom in/out<br />
        Drag — rotate<br />
        Right-drag — pan<br />
        Ctrl+Scroll — time granularity<br />
        E+Scroll — cluster detail
      </div>
    </div>
  );
}

function SettingsPanel({ maxPlanes, onMaxPlanesChange, windowOffset, onWindowOffsetChange, maxWindowOffset, totalPeriods, granularity }) {
  if (granularity === 'all') return null;

  return (
    <div style={{
      position: 'absolute',
      bottom: 24,
      left: 24,
      color: 'rgba(60,55,50,0.75)',
      fontFamily: '"DM Sans", sans-serif',
      fontSize: 12,
      background: 'rgba(253,251,247,0.9)',
      padding: '12px 16px',
      borderRadius: 8,
      border: '1px solid rgba(60,55,50,0.1)',
      display: 'flex',
      flexDirection: 'column',
      gap: 8,
      minWidth: 220,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <label style={{ minWidth: 70 }}>Planes:</label>
        <input
          type="range"
          min={1}
          max={Math.max(totalPeriods, 1)}
          value={Math.min(maxPlanes, totalPeriods)}
          onChange={(e) => {
            onMaxPlanesChange(parseInt(e.target.value));
            onWindowOffsetChange(0);
          }}
          style={{ flex: 1 }}
        />
        <span style={{ minWidth: 20, textAlign: 'right', fontWeight: 600 }}>
          {Math.min(maxPlanes, totalPeriods)}
        </span>
      </div>
      {maxWindowOffset > 0 && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <label style={{ minWidth: 70 }}>Window:</label>
          <input
            type="range"
            min={0}
            max={maxWindowOffset}
            value={windowOffset}
            onChange={(e) => onWindowOffsetChange(parseInt(e.target.value))}
            style={{ flex: 1 }}
          />
        </div>
      )}
    </div>
  );
}
