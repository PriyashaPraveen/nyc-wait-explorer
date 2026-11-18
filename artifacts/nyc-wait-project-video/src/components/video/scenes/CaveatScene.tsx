import { motion } from 'framer-motion';
import { C, EASE, OUT } from './shared';

export function CaveatScene() {
  return (
    <motion.div
      className="absolute inset-0"
      style={{ background: C.ink }}
      initial={{ clipPath: 'inset(0 0 0 100%)' }}
      animate={{ clipPath: 'inset(0 0 0 0%)' }}
      exit={{ opacity: 0, scale: 1.04 }}
      transition={{ duration: 0.7, ease: EASE }}
    >
      <div className="absolute" style={{ left: '8vw', right: '8vw', top: '22vh' }}>
        <motion.div className="f-mono uppercase" style={{ fontSize: '1.9vh', letterSpacing: '0.22em', color: C.amber }}
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.5 }}>
          Read it honestly
        </motion.div>
        <motion.div className="f-disp" style={{ fontSize: '9.5vh', lineHeight: 1.05, color: C.bg, marginTop: '3vh', letterSpacing: '-0.02em' }}
          initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.6, duration: 0.8, ease: OUT }}>
          Long waits are a <i style={{ color: C.teal }}>risk proxy</i>&nbsp;—
        </motion.div>
        <motion.div className="f-disp" style={{ fontSize: '9.5vh', lineHeight: 1.05, color: C.bg, letterSpacing: '-0.02em', position: 'relative', display: 'inline-block' }}
          initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 1.4, duration: 0.8, ease: OUT }}>
          not observed cancellations.
          <motion.span className="absolute left-0 right-0" style={{ bottom: '-0.6vh', height: '0.6vh', background: C.amber, transformOrigin: 'left' }}
            initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ delay: 2.1, duration: 0.7, ease: EASE }} />
        </motion.div>
        <motion.div className="f-mono" style={{ fontSize: '2.1vh', color: `${C.bg}BB`, marginTop: '6vh', lineHeight: 1.8 }}
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 2.6, duration: 0.6 }}>
          Completed trips only · Opportunity figures are assumption-based scenarios<br />
          Sample-only results · No citywide extrapolation
        </motion.div>
      </div>
    </motion.div>
  );
}
