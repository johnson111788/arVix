/**
 * Load real pipeline data from public/data/ directory.
 */

const DATA_BASE = import.meta.env.BASE_URL + 'data';

let metaCache = null;

export async function loadMeta() {
  if (metaCache) return metaCache;
  const res = await fetch(`${DATA_BASE}/meta.json`);
  metaCache = await res.json();
  return metaCache;
}

const bucketCache = {};

export async function loadBucket(granularity, period) {
  const key = `${granularity}/${period}`;
  if (bucketCache[key]) return bucketCache[key];
  const res = await fetch(`${DATA_BASE}/${key}.json`);
  const data = await res.json();
  bucketCache[key] = data;
  return data;
}

/**
 * Load all buckets for a given granularity.
 */
export async function loadGranularity(granularity) {
  const meta = await loadMeta();
  const periods = meta.time_buckets[granularity];
  if (!periods) return {};

  const results = {};
  await Promise.all(
    periods.map(async (period) => {
      try {
        results[period] = await loadBucket(granularity, period);
      } catch (e) {
        console.warn(`Failed to load ${granularity}/${period}:`, e);
      }
    })
  );
  return results;
}
