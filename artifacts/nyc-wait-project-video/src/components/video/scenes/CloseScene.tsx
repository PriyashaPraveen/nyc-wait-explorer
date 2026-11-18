import { motion } from 'framer-motion';
import { C, EASE, OUT, Kicker } from './shared';

export function CloseScene() {
  return (
    <motion.div
      className="absolute inset-0"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.6 }}
    >
      {/* clock dial: the amber 8-minute arc becomes a schedule marker */}
      <svg className="absolute" style={{ right: '7vw', top: '14vh', height: '44vh', width: '44vh' }} viewBox="0 0 100 100">
        <circle cx="50" cy="50" r="44" fill="none" stroke={C.ink} strokeOpacity="0.15" strokeWidth="1" />
        {Array.from({ length: 60 }, (_, i) => (
          <line key={i} x1="50" y1="8" x2="50" y2={i % 5 === 0 ? 13 : 10.5} stroke={C.ink} strokeOpacity={i % 5 === 0 ? 0.6 : 0.25}
            strokeWidth={i % 5 === 0 ? 1 : 0.5} transform={`rotate(${i * 6} 50 50)`} />
        ))}
        <motion.circle cx="50" cy="50" r="36" fill="none" stroke={C.amber} strokeWidth="5"
          transform="rotate(-90 50 50)"
          initial={{ pathLength: 0 }} animate={{ pathLength: 8 / 60 }} transition={{ delay: 0.4, duration: 1, ease: EASE }} />
        <motion.g initial={{ rotate: 0 }} animate={{ rotate: 48 }} transition={{ delay: 0.4, duration: 1, ease: EASE }} style={{ originX: '50px', originY: '50px' }}>
          <line x1="50" y1="50" x2="50" y2="18" stroke={C.ink} strokeWidth="1.6" strokeLinecap="round" />
        </motion.g>
        <circle cx="50" cy="50" r="2.4" fill={C.ink} />
        <motion.text x="50" y="68" textAnchor="middle" fontSize="6" fill={C.deep} fontFamily="JetBrains Mono"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.4 }}>SCHEDULE</motion.text>
      </svg>

      <div className="absolute" style={{ left: '8vw', top: '13vh', width: '52vw' }}>
        <Kicker delay={0.2} color={C.amber}>Recommended lever</Kicker>
        <motion.div className="f-disp" style={{ fontSize: '7.6vh', lineHeight: 1.04, color: C.ink, marginTop: '2.5vh', letterSpacing: '-0.02em' }}
          initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.3, duration: 0.8, ease: OUT }}>
          Nudge a <i style={{ color: C.deep }}>scheduled ride</i> where predicted waits run long.
        </motion.div>
        <motion.div style={{ fontSize: '2.5vh', color: C.soft, marginTop: '2.5vh', lineHeight: 1.5 }}
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.2, duration: 0.6 }}>
          Worst zone/hour windows only. Validate with a geo-clustered experiment, because riders share driver supply.
        </motion.div>
      </div>

      <motion.div
        className="absolute flex items-end justify-between"
        style={{ left: '8vw', right: '7vw', bottom: '8vh', borderTop: `2px solid ${C.ink}`, paddingTop: '2.2vh' }}
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 2.2, duration: 0.8, ease: OUT }}
      >
        <div className="f-disp" style={{ fontSize: '4.6vh', color: C.ink, letterSpacing: '-0.02em' }}>
          NYC Ride-Hail <i style={{ color: C.amber }}>Wait Time</i> Explorer
        </div>
        <div className="f-mono" style={{ fontSize: '1.8vh', color: C.soft, letterSpacing: '0.14em' }}>PYTHON · STREAMLIT · PLOTLY · TLC JAN 2025</div>
      </motion.div>
    </motion.div>
  );
}
