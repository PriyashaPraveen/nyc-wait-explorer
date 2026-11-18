import { useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { useSceneTimer } from '@/lib/video';
import { C, OUT, Kicker, ScenePush } from './shared';

const PAGES = [
  { name: 'Overview', line: 'Trip count, median wait, long-wait share, fare' },
  { name: 'Hotspots', line: 'Day × hour heatmap and top 15 zones' },
  { name: 'Segments', line: 'Airport, borough, time and distance' },
  { name: 'Rider friction', line: 'Arrival-to-pickup delay by hour & borough' },
  { name: 'Opportunity sizing', line: 'Assumption sliders, auditable scenario math' },
  { name: 'Recommendation', line: 'Lever, guardrails, experiment design' },
];
const STEP = 1250;
const START = 900;

function seeded(i: number) { const x = Math.sin(i * 12.9898) * 43758.5453; return x - Math.floor(x); }

function Panel({ i }: { i: number }) {
  const stg = (k: number) => ({ delay: 0.05 + k * 0.025, duration: 0.45, ease: OUT });
  if (i === 0) return (
    <div className="grid grid-cols-4 gap-[1.2vw] h-full content-start">
      {[['Trips analyzed', '988,238'], ['Median wait', '2.8 min'], ['Waited >8 min', '7.5%'], ['Threshold', '>8 min']].map(([k, v], j) => (
        <motion.div key={k} initial={{ y: 20, opacity: 0 }} animate={{ y: 0, opacity: 1 }} transition={stg(j * 3)}
          style={{ background: C.bg, padding: '2vh 1vw', borderTop: `4px solid ${j === 2 ? C.amber : C.teal}` }}>
          <div className="f-mono" style={{ fontSize: '1.5vh', color: C.soft }}>{k}</div>
          <div className="f-disp" style={{ fontSize: '4.2vh', color: C.ink }}>{v}</div>
        </motion.div>
      ))}
      <div className="col-span-4 flex items-end gap-[0.3vw]" style={{ height: '26vh', marginTop: '2vh' }}>
        {Array.from({ length: 36 }, (_, j) => (
          <motion.div key={j} className="flex-1" initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} transition={stg(j)}
            style={{ transformOrigin: 'bottom', height: `${100 * Math.exp(-((j - 7) ** 2) / 40) + 4}%`, background: j > 16 ? C.amber : C.teal }} />
        ))}
      </div>
    </div>
  );
  if (i === 1) return (
    <div className="grid h-full" style={{ gridTemplateColumns: 'repeat(24, 1fr)', gridTemplateRows: 'repeat(7, 1fr)', gap: '3px' }}>
      {Array.from({ length: 168 }, (_, j) => {
        const h = j % 24, d = Math.floor(j / 24);
        const v = Math.min(1, 0.25 + 0.5 * Math.exp(-((h - 18) ** 2) / 8) + 0.3 * (d >= 4 && (h > 21 || h < 3) ? 1 : 0) + seeded(j) * 0.2);
        return (
          <motion.div key={j} initial={{ opacity: 0, scale: 0.4 }} animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: (h + d) * 0.02, duration: 0.3 }}
            style={{ background: v > 0.75 ? '#154C75' : v > 0.5 ? C.teal : '#BFDCE3' }} />
        );
      })}
    </div>
  );
  if (i === 2) return (
    <div className="grid grid-cols-2 gap-[2vw] h-full">
      {[['Airport vs non-airport', [62, 38]], ['Pickup borough', [40, 55, 30, 70, 48]], ['Time segment', [35, 60, 45]], ['Trip length', [30, 50, 66]]].map(([t, vals], k) => (
        <div key={t as string} className="flex flex-col">
          <div className="f-mono" style={{ fontSize: '1.5vh', color: C.soft }}>{t as string}</div>
          <div className="flex-1 flex items-end gap-[0.6vw]" style={{ borderBottom: `1px solid ${C.ink}55` }}>
            {(vals as number[]).map((v, j) => (
              <motion.div key={j} className="flex-1" initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} transition={stg(k * 4 + j)}
                style={{ transformOrigin: 'bottom', height: `${v}%`, background: v === Math.max(...(vals as number[])) ? C.amber : C.teal }} />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
  if (i === 3) return (
    <div className="flex flex-col h-full justify-around">
      {['Bronx', 'Brooklyn', 'Manhattan', 'Queens', 'Staten Island'].map((b, r) => (
        <div key={b} className="flex items-center gap-[1vw]">
          <span className="f-mono" style={{ width: '9vw', fontSize: '1.6vh', color: C.soft }}>{b}</span>
          <div className="flex-1 grid gap-[2px]" style={{ gridTemplateColumns: 'repeat(24,1fr)', height: '4.5vh' }}>
            {Array.from({ length: 24 }, (_, h) => {
              const v = seeded(r * 24 + h) * 0.5 + (r === 3 && (h > 5 && h < 10) ? 0.5 : 0);
              return <motion.div key={h} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: (r + h) * 0.015 }}
                style={{ background: v > 0.6 ? '#154C75' : v > 0.3 ? C.teal : '#D4E7EC' }} />;
            })}
          </div>
        </div>
      ))}
    </div>
  );
  if (i === 4) return (
    <div className="grid h-full" style={{ gridTemplateColumns: '1fr 1.3fr', gap: '2.5vw' }}>
      <div className="flex flex-col justify-around">
        {[['Wait threshold', 8 / 60, '8 min'], ['Would cancel (assumed)', 0.25, '25%'], ['Recoverable (assumed)', 0.3, '30%']].map(([l, p, v], j) => (
          <div key={l as string}>
            <div className="flex justify-between f-mono" style={{ fontSize: '1.5vh', color: C.soft }}><span>{l as string}</span><span style={{ color: C.ink }}>{v as string}</span></div>
            <div style={{ height: '0.6vh', background: C.muted, marginTop: '1vh', position: 'relative' }}>
              <motion.div initial={{ width: 0 }} animate={{ width: `${(p as number) * 100}%` }} transition={stg(j * 4)} style={{ height: '100%', background: C.amber }} />
            </div>
          </div>
        ))}
      </div>
      <motion.div className="f-mono" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.25 }}
        style={{ background: C.bg, padding: '2.5vh 1.5vw', fontSize: '1.8vh', lineHeight: 2, color: C.ink }}>
        <div>affected = count(wait &gt; t)</div>
        <div>lost = affected × c</div>
        <div>at risk = lost × avg fare</div>
        <div>recoverable = lost × r</div>
        <div style={{ color: C.amber, marginTop: '1vh' }}>Scenarios, not measured losses.</div>
      </motion.div>
    </div>
  );
  return (
    <div className="flex flex-col justify-around h-full">
      {['Problem', 'Key finding', 'Recommended lever', 'Guardrails', 'Geo experiment'].map((t, j) => (
        <motion.div key={t} className="flex items-center gap-[1vw]" initial={{ x: 30, opacity: 0 }} animate={{ x: 0, opacity: 1 }} transition={stg(j * 3)}
          style={{ borderBottom: `1px solid ${C.ink}22`, paddingBottom: '1vh' }}>
          <span style={{ width: '1.6vh', height: '1.6vh', background: j === 2 ? C.amber : C.teal }} />
          <span className="f-disp" style={{ fontSize: '3.2vh', color: C.ink }}>{t}</span>
        </motion.div>
      ))}
    </div>
  );
}

export function PagesScene() {
  const [active, setActive] = useState(0);
  useSceneTimer(PAGES.slice(1).map((_, k) => ({ time: START + STEP * (k + 1), callback: () => setActive(k + 1) })));
  return (
    <ScenePush>
      <div className="absolute" style={{ left: '6vw', top: '7vh' }}>
        <Kicker delay={0.4}>Six pages · Python · Streamlit · Plotly</Kicker>
      </div>
      <motion.div
        className="absolute flex"
        style={{ left: '6vw', right: '6vw', top: '13vh', bottom: '8vh', background: '#FBF8F1', boxShadow: '0 3vh 6vh -3vh #10324A40', border: `1px solid ${C.ink}22` }}
        initial={{ y: 60, opacity: 0, rotateX: 8 }}
        animate={{ y: 0, opacity: 1, rotateX: 0 }}
        transition={{ delay: 0.3, duration: 0.9, ease: OUT }}
      >
        <div style={{ width: '22vw', background: C.ink, padding: '3vh 1.4vw', color: C.bg }}>
          <div className="f-mono" style={{ fontSize: '1.5vh', opacity: 0.6, letterSpacing: '0.15em' }}>NYC WAIT EXPLORER</div>
          <div style={{ marginTop: '3vh' }}>
            {PAGES.map((p, j) => (
              <div key={p.name} className="relative" style={{ padding: '1.5vh 1vw' }}>
                {active === j && (
                  <motion.div layoutId="pg-hl" className="absolute inset-0" style={{ background: C.teal }} transition={{ duration: 0.45, ease: OUT }} />
                )}
                <span className="relative f-disp" style={{ fontSize: '2.7vh', color: active === j ? C.ink : `${C.bg}AA` }}>
                  <span className="f-mono" style={{ fontSize: '1.5vh', marginRight: '0.8vw' }}>{j + 1}</span>{p.name}
                </span>
              </div>
            ))}
          </div>
        </div>
        <div className="flex-1 flex flex-col" style={{ padding: '4vh 2.5vw' }}>
          <AnimatePresence mode="wait">
            <motion.div key={active} className="flex flex-col h-full"
              initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -12 }} transition={{ duration: 0.3 }}>
              <div className="f-disp" style={{ fontSize: '5.4vh', color: C.ink, letterSpacing: '-0.02em', lineHeight: 1 }}>{PAGES[active].name}</div>
              <div style={{ fontSize: '2.2vh', color: C.soft, margin: '1vh 0 3vh' }}>{PAGES[active].line}</div>
              <div className="flex-1" style={{ minHeight: 0 }}><Panel i={active} /></div>
            </motion.div>
          </AnimatePresence>
        </div>
      </motion.div>
    </ScenePush>
  );
}
