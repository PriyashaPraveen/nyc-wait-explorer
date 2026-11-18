import { motion } from 'framer-motion';
import { C, EASE, OUT, Counter, Kicker, ScenePush, HIST, HIST_MAX } from './shared';

// 30 bars at 0.5-min width cover 0–15 min; 8 min sits at bar 16
const CUT = 16;

export function StatsScene() {
  return (
    <ScenePush>
      <div className="absolute" style={{ left: '7vw', top: '11vh', width: '30vw' }}>
        <Kicker delay={0.5}>Rider wait · request → driver on scene</Kicker>
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.8, duration: 0.6, ease: OUT }}>
          <div className="f-disp" style={{ fontSize: '19vh', lineHeight: 0.95, color: C.deep, letterSpacing: '-0.04em', marginTop: '3vh' }}>
            <Counter to={2.8} decimals={1} delay={0.9} duration={1.4} />
            <span style={{ fontSize: '6vh', fontStyle: 'italic', marginLeft: '1vw' }}>min</span>
          </div>
          <div style={{ fontSize: '2.6vh', color: C.soft }}>median wait</div>
        </motion.div>
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 2.6, duration: 0.6, ease: OUT }}
          style={{ marginTop: '4.5vh', borderTop: `0.5vh solid ${C.amber}`, paddingTop: '2vh' }}>
          <div className="f-disp" style={{ fontSize: '13vh', lineHeight: 0.95, color: C.amber, letterSpacing: '-0.04em' }}>
            <Counter to={7.5} decimals={1} suffix="%" delay={2.7} duration={1.2} />
          </div>
          <div style={{ fontSize: '2.6vh', color: C.ink }}>waited <b>more than 8 minutes</b></div>
        </motion.div>
      </div>

      <div className="absolute" style={{ left: '42vw', right: '6vw', top: '14vh', bottom: '16vh' }}>
        <div className="absolute inset-0 flex items-end" style={{ gap: '0.35vw', borderBottom: `2px solid ${C.ink}` }}>
          {HIST.map((v, i) => (
            <motion.div
              key={i}
              className="flex-1"
              style={{ height: `${(v / HIST_MAX) * 100}%`, transformOrigin: 'bottom' }}
              initial={{ scaleY: 0, backgroundColor: C.teal }}
              animate={{ scaleY: 1, backgroundColor: i >= CUT ? C.amber : C.teal }}
              transition={{
                scaleY: { delay: 0.7 + i * 0.035, duration: 0.8, ease: OUT },
                backgroundColor: { delay: 2.4 + (i - CUT) * 0.04, duration: 0.4 },
              }}
            />
          ))}
        </div>
        <motion.div
          className="absolute"
          style={{ left: `${(CUT / 30) * 100}%`, top: '-4vh', bottom: 0, borderLeft: `3px dashed ${C.amber}`, transformOrigin: 'top' }}
          initial={{ scaleY: 0 }}
          animate={{ scaleY: 1 }}
          transition={{ delay: 1.9, duration: 0.6, ease: EASE }}
        >
          <motion.span className="f-mono absolute whitespace-nowrap" style={{ top: 0, left: '1vw', fontSize: '1.9vh', color: C.amber }}
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 2.3 }}>
            8-minute proxy threshold
          </motion.span>
        </motion.div>
        <div className="absolute f-mono flex justify-between" style={{ left: 0, right: 0, bottom: '-4vh', fontSize: '1.8vh', color: C.soft }}>
          <span>0</span><span>5</span><span>10</span><span>15 min</span>
        </div>
      </div>
      <motion.div
        className="absolute f-disp"
        style={{ left: '42vw', bottom: '5vh', fontSize: '3.4vh', fontStyle: 'italic', color: C.ink }}
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 4.2, duration: 0.7, ease: OUT }}
      >
        Most riders wait a little. Some wait much longer.
      </motion.div>
    </ScenePush>
  );
}
