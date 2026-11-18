import { motion } from 'framer-motion';
import { C, EASE, OUT, Kicker } from './shared';

const LINE1 = ['Where', 'do'];
const HOT = ['long', 'pickup', 'waits'];
const LINE2 = ['create', 'the', 'greatest', 'rider', 'risk?'];

export function OpenScene() {
  let i = 0;
  const word = (w: string, hot = false) => {
    const d = 0.5 + i++ * 0.09;
    return (
      <span key={w + i} className="inline-block overflow-hidden align-bottom" style={{ paddingRight: '0.24em', paddingBottom: '0.08em' }}>
        <motion.span
          className="inline-block"
          style={{ color: hot ? C.amber : C.ink, fontStyle: hot ? 'italic' : 'normal' }}
          initial={{ y: '110%' }}
          animate={{ y: '0%' }}
          transition={{ delay: d, duration: 0.8, ease: OUT }}
        >
          {w}
        </motion.span>
      </span>
    );
  };
  return (
    <motion.div
      className="absolute inset-0"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ x: '-40%', opacity: 0 }}
      transition={{ duration: 0.7, ease: EASE }}
    >
      <div className="absolute" style={{ left: '8vw', top: '18vh', right: '8vw' }}>
        <Kicker delay={0.1}>PM case study / Uber / January 2025 / NYC TLC</Kicker>
        <motion.h1
          className="f-disp"
          style={{ fontSize: '10.5vh', lineHeight: 1.02, fontWeight: 400, letterSpacing: '-0.025em', marginTop: '4vh', maxWidth: '80vw' }}
          initial={{ scale: 1.04 }}
          animate={{ scale: 1 }}
          transition={{ duration: 4.5, ease: 'linear' }}
        >
          {LINE1.map((w) => word(w))}
          {HOT.map((w) => word(w, true))}
          <br />
          {LINE2.map((w) => word(w))}
        </motion.h1>
        <motion.div
          style={{ height: '0.6vh', background: C.amber, transformOrigin: 'left', marginTop: '5vh', width: '62vw' }}
          initial={{ scaleX: 0 }}
          animate={{ scaleX: 1 }}
          transition={{ delay: 2.0, duration: 1.1, ease: EASE }}
        />
        <motion.div
          className="f-mono flex justify-between"
          style={{ width: '62vw', marginTop: '1.6vh', fontSize: '1.9vh', color: C.soft }}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 2.7, duration: 0.6 }}
        >
          <span>request</span>
          <span style={{ color: C.amber }}>8 min ▸ long wait</span>
          <span>driver on scene</span>
        </motion.div>
      </div>
      <motion.div
        className="absolute f-disp"
        style={{ right: '7vw', bottom: '9vh', fontSize: '3.2vh', fontStyle: 'italic', color: C.deep }}
        initial={{ opacity: 0, x: 30 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ delay: 3.3, duration: 0.8, ease: OUT }}
      >
        The NYC Ride-Hail Wait Time Explorer
      </motion.div>
    </motion.div>
  );
}
