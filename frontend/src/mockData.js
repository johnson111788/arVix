/**
 * Generate mock data for development.
 * Simulates the output of the Python pipeline.
 */

// Cluster definitions with hierarchy
const CLUSTERS_L0 = [
  { id: 0, label: 'Natural Language Processing', hue: 220 },
  { id: 1, label: 'Computer Vision', hue: 150 },
  { id: 2, label: 'Reinforcement Learning', hue: 30 },
  { id: 3, label: 'LLM Agents', hue: 280 },
  { id: 4, label: 'Robotics', hue: 0 },
];

const CLUSTERS_L1 = [
  { id: 0, label: 'Machine Translation', parent: 0, hue: 210 },
  { id: 1, label: 'Text Generation', parent: 0, hue: 225 },
  { id: 2, label: 'Sentiment Analysis', parent: 0, hue: 235 },
  { id: 3, label: 'Object Detection', parent: 1, hue: 140 },
  { id: 4, label: 'Image Segmentation', parent: 1, hue: 155 },
  { id: 5, label: 'Video Understanding', parent: 1, hue: 165 },
  { id: 6, label: 'Image Generation', parent: 1, hue: 145 },
  { id: 7, label: 'Multi-Agent Systems', parent: 3, hue: 270 },
  { id: 8, label: 'Tool Use & Planning', parent: 3, hue: 285 },
  { id: 9, label: 'Policy Optimization', parent: 2, hue: 25 },
  { id: 10, label: 'Sim-to-Real', parent: 4, hue: 5 },
  { id: 11, label: 'Manipulation', parent: 4, hue: 350 },
];

const CLUSTERS_L2 = [
  { id: 0, label: 'YOLO Variants', parent: 3, hue: 138 },
  { id: 1, label: 'DETR-based', parent: 3, hue: 142 },
  { id: 2, label: 'SAM & Variants', parent: 4, hue: 152 },
  { id: 3, label: 'Diffusion Models', parent: 6, hue: 143 },
  { id: 4, label: 'GAN-based', parent: 6, hue: 148 },
  { id: 5, label: 'Code Agents', parent: 8, hue: 282 },
  { id: 6, label: 'Web Agents', parent: 8, hue: 288 },
  { id: 7, label: 'RAG Systems', parent: 1, hue: 222 },
  { id: 8, label: 'RLHF / DPO', parent: 9, hue: 22 },
  { id: 9, label: 'Dexterous Grasp', parent: 11, hue: 348 },
];

function seededRandom(seed) {
  let s = seed;
  return () => {
    s = (s * 16807 + 0) % 2147483647;
    return s / 2147483647;
  };
}

/**
 * Generate a contour path (ellipse-ish) around a center point.
 */
function generateContour(cx, cy, rx, ry, rng, nPoints = 40) {
  const path = [];
  for (let i = 0; i < nPoints; i++) {
    const angle = (2 * Math.PI * i) / nPoints;
    const noise = 0.8 + rng() * 0.4;
    const x = cx + rx * Math.cos(angle) * noise;
    const y = cy + ry * Math.sin(angle) * noise;
    path.push([parseFloat(x.toFixed(3)), parseFloat(y.toFixed(3))]);
  }
  path.push(path[0]); // close the path
  return path;
}

/**
 * Generate trend multiplier for a cluster over time.
 * Some clusters grow, some shrink, some stay stable.
 */
function getTrendMultiplier(clusterId, periodIndex, totalPeriods) {
  const t = periodIndex / Math.max(totalPeriods - 1, 1);
  // LLM Agents (id 3) → growing fast
  if (clusterId === 3) return 0.3 + t * 1.5;
  // Computer Vision (id 1) → stable
  if (clusterId === 1) return 0.9 + t * 0.2;
  // RL (id 2) → slightly declining
  if (clusterId === 2) return 1.1 - t * 0.4;
  // NLP (id 0) → moderate growth
  if (clusterId === 0) return 0.7 + t * 0.6;
  // Robotics (id 4) → growing
  if (clusterId === 4) return 0.5 + t * 1.0;
  return 0.8 + t * 0.4;
}

/**
 * Generate cluster positions (fixed centers in UMAP-like space).
 */
const L0_CENTERS = {
  0: [-5, 3],    // NLP
  1: [4, -2],    // CV
  2: [-3, -5],   // RL
  3: [0, 5],     // LLM Agents
  4: [6, 3],     // Robotics
};

function getL1Center(cluster) {
  const parent = L0_CENTERS[cluster.parent];
  const rng = seededRandom(cluster.id * 1000 + 42);
  return [parent[0] + (rng() - 0.5) * 4, parent[1] + (rng() - 0.5) * 4];
}

function getL2Center(cluster) {
  const l1 = CLUSTERS_L1.find(c => c.id === cluster.parent);
  const l1Center = getL1Center(l1);
  const rng = seededRandom(cluster.id * 2000 + 99);
  return [l1Center[0] + (rng() - 0.5) * 2, l1Center[1] + (rng() - 0.5) * 2];
}

/**
 * Generate a full time bucket's data.
 */
function generateBucketData(period, periodIndex, totalPeriods, granularity) {
  const rng = seededRandom(periodIndex * 7919 + 31);
  const basePaperCount = granularity === 'yearly' ? 5000 :
    granularity === 'quarterly' ? 1500 :
    granularity === 'monthly' ? 500 : 150;

  const clusters = { L0: [], L1: [], L2: [] };

  // L0 clusters
  for (const cl of CLUSTERS_L0) {
    const trend = getTrendMultiplier(cl.id, periodIndex, totalPeriods);
    const center = L0_CENTERS[cl.id];
    const size = (1.5 + rng() * 0.5) * Math.sqrt(trend);
    const contour = generateContour(center[0], center[1], size * 1.5, size * 1.2, rng);
    clusters.L0.push({
      id: cl.id,
      label: cl.label,
      color: `hsl(${cl.hue}, 30%, 70%)`,
      center,
      contour,
      paper_count: Math.round(basePaperCount * trend * (0.8 + rng() * 0.4)),
    });
  }

  // L1 clusters
  for (const cl of CLUSTERS_L1) {
    const parentTrend = getTrendMultiplier(cl.parent, periodIndex, totalPeriods);
    const trend = parentTrend * (0.7 + rng() * 0.6);
    const center = getL1Center(cl);
    const size = (0.8 + rng() * 0.3) * Math.sqrt(trend);
    const contour = generateContour(center[0], center[1], size, size * 0.8, rng);
    clusters.L1.push({
      id: cl.id,
      label: cl.label,
      parent: cl.parent,
      color: `hsl(${cl.hue}, 30%, 65%)`,
      center,
      contour,
      paper_count: Math.round(basePaperCount * 0.3 * trend * (0.8 + rng() * 0.4)),
    });
  }

  // L2 clusters
  for (const cl of CLUSTERS_L2) {
    const l1 = CLUSTERS_L1.find(c => c.id === cl.parent);
    const parentTrend = getTrendMultiplier(l1.parent, periodIndex, totalPeriods);
    const trend = parentTrend * (0.5 + rng() * 0.5);
    const center = getL2Center(cl);
    const size = (0.5 + rng() * 0.2) * Math.sqrt(trend);
    const contour = generateContour(center[0], center[1], size * 0.7, size * 0.6, rng);
    clusters.L2.push({
      id: cl.id,
      label: cl.label,
      parent: cl.parent,
      color: `hsl(${cl.hue}, 30%, 60%)`,
      center,
      contour,
      paper_count: Math.round(basePaperCount * 0.08 * trend * (0.8 + rng() * 0.4)),
    });
  }

  return { period, granularity, paper_count: basePaperCount, clusters };
}

/**
 * Generate all mock data for all granularities.
 */
export function generateMockData() {
  const granularities = {
    yearly: ['2024', '2025'],
    quarterly: ['2024-Q3', '2024-Q4', '2025-Q1', '2025-Q2'],
    monthly: ['2024-10', '2024-11', '2024-12', '2025-01', '2025-02', '2025-03'],
    weekly: [
      '2025-W01', '2025-W02', '2025-W03', '2025-W04',
      '2025-W05', '2025-W06', '2025-W07', '2025-W08',
      '2025-W09', '2025-W10', '2025-W11', '2025-W12',
    ],
  };

  const data = {};
  for (const [gran, periods] of Object.entries(granularities)) {
    data[gran] = {};
    for (let i = 0; i < periods.length; i++) {
      data[gran][periods[i]] = generateBucketData(periods[i], i, periods.length, gran);
    }
  }

  const meta = {
    granularities: Object.keys(granularities),
    time_buckets: granularities,
    cluster_levels: ['L0', 'L1', 'L2'],
    coord_bounds: { x_min: -10, x_max: 10, y_min: -10, y_max: 10 },
  };

  return { data, meta };
}
