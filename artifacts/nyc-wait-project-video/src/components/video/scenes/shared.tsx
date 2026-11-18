import { useEffect, useRef, type ReactNode } from 'react';
import { animate, motion } from 'framer-motion';

export const C = {
  bg: '#F2ECDF',
  muted: '#E7DFCE',
  ink: '#10324A',
  deep: '#154C75',
  teal: '#61A9BD',
  amber: '#E98E2E',
  soft: '#4E6474',
};

export const EASE = [0.76, 0, 0.24, 1] as const;
export const OUT = [0.16, 1, 0.3, 1] as const;

export function ScenePush({ children, bg = 'transparent' }: { children: ReactNode; bg?: string }) {
  return (
    <motion.div
      className="absolute inset-0 overflow-hidden"
      style={{ background: bg }}
      initial={{ x: '100%', opacity: 0.4 }}
      animate={{ x: '0%', opacity: 1 }}
      exit={{ x: '-35%', opacity: 0 }}
      transition={{ duration: 0.75, ease: EASE }}
    >
      {children}
    </motion.div>
  );
}

export function Counter({
  to, from = 0, delay = 0, duration = 1.2, decimals = 0, suffix = '',
}: { to: number; from?: number; delay?: number; duration?: number; decimals?: number; suffix?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const fmt = (v: number) =>
      v.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + suffix;
    if (ref.current) ref.current.textContent = fmt(from);
    const c = animate(from, to, {
      delay, duration, ease: OUT,
      onUpdate: (v) => { if (ref.current) ref.current.textContent = fmt(v); },
    });
    return () => c.stop();
  }, [to, from, delay, duration, decimals, suffix]);
  return <span ref={ref} style={{ fontVariantNumeric: 'tabular-nums' }} />;
}

export function Kicker({ children, delay = 0, color = C.soft }: { children: ReactNode; delay?: number; color?: string }) {
  return (
    <motion.div
      className="f-mono uppercase"
      style={{ fontSize: '1.9vh', letterSpacing: '0.22em', color }}
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay, duration: 0.6, ease: OUT }}
    >
      {children}
    </motion.div>
  );
}

// Wait-time histogram shape (approximate log-normal, median ~2.8 min)
export const HIST = Array.from({ length: 30 }, (_, i) => {
  const x = i * 0.5 + 0.25;
  const mu = Math.log(3.1), s = 0.62;
  return Math.exp(-((Math.log(x) - mu) ** 2) / (2 * s * s)) / x;
});
export const HIST_MAX = Math.max(...HIST);
