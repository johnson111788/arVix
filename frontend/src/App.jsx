import { useState, useEffect } from 'react';
import { ArVixScene } from './components/Scene';
import { loadMeta, loadGranularity } from './dataLoader';

function App() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    async function init() {
      try {
        const meta = await loadMeta();
        // Pre-load all granularities
        const allData = {};
        for (const gran of meta.granularities) {
          allData[gran] = await loadGranularity(gran);
        }
        setData({ data: allData, meta });
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    }
    init();
  }, []);

  if (loading) {
    return (
      <div style={{
        width: '100vw', height: '100vh', background: '#FDFBF7',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        flexDirection: 'column', gap: 12,
      }}>
        <div style={{ fontFamily: '"Instrument Serif", serif', fontSize: 32, color: 'rgba(40,35,30,0.85)' }}>
          arVix
        </div>
        <div style={{ fontFamily: '"DM Sans", sans-serif', fontSize: 14, color: 'rgba(60,55,50,0.5)' }}>
          Loading data...
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div style={{
        width: '100vw', height: '100vh', background: '#FDFBF7',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        color: '#c44', fontFamily: '"DM Sans", sans-serif', fontSize: 14,
      }}>
        Error: {error}
      </div>
    );
  }

  return <ArVixScene mockData={data} />;
}

export default App;
