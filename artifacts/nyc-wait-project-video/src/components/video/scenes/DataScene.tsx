import { motion } from 'framer-motion';
import { C, OUT, Counter, Kicker, ScenePush } from './shared';

const ROWS = [
  { n: 20405666, label: 'TLC high-volume records, January 2025', tag: 'source' },
  { n: 15356455, label: 'Uber (HV0003) with a driver-arrival time', tag: 'eligible' },
  { n: 1000000, label: 'Uniform sample, no replacement, seed 42', tag: 'sampled' },
  { n: 988238, label: 'Cleaned: waits between 0 and 60 minutes', tag: 'analyzed' },
];

export function DataScene() {
  return (
    <ScenePush>
      <div className="absolute" style={{ left: '8vw', top: '11vh', right: '8vw' }}>
        <Kicker delay={0.5}>The data · one month of completed trips</Kicker>
        <div style={{ marginTop: '4.5vh' }}>
          {ROWS.map((r, i) => {
            const last = i === ROWS.length - 1;
            const d = 0.7 + i * 1.05;
            return (
              <motion.div
                key={r.tag}
                className="grid items-center"
                style={{
                  gridTemplateColumns: '11vw 1fr 38vw',
                  borderTop: `1px solid ${C.ink}33`,
                  padding: last ? '2.6vh 0' : '1.5vh 0',
                }}
                initial={{ opacity: 0, y: 24 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: d, duration: 0.6, ease: OUT }}
              >
                <span className="f-mono uppercase" style={{ fontSize: '1.8vh', letterSpacing: '0.18em', color: last ? C.amber : C.soft }}>
                  {String(i + 1).padStart(2, '0')} · {r.tag}
                </span>
                <div>
                  <div
                    className="f-disp"
                    style={{
                      fontSize: last ? '13vh' : '6vh', lineHeight: 1, letterSpacing: '-0.03em',
                      color: last ? C.deep : C.ink, fontWeight: last ? 500 : 350,
                    }}
                  >
                    <Counter to={r.n} from={last ? 1000000 : 0} delay={d} duration={last ? 1.3 : 0.9} />
                  </div>
                  <div style={{ fontSize: '2.2vh', color: C.soft, marginTop: '0.6vh' }}>{r.label}</div>
                </div>
                <div style={{ height: last ? '3vh' : '1.6vh', background: C.muted }}>
                  <motion.div
                    style={{ height: '100%', background: last ? C.teal : C.ink, transformOrigin: 'left' }}
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: r.n / ROWS[0].n }}
                    transition={{ delay: d + 0.2, duration: 0.9, ease: OUT }}
                  />
                </div>
              </motion.div>
            );
          })}
        </div>
      </div>
    </ScenePush>
  );
}
