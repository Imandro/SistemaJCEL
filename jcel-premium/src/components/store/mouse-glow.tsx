"use client";

import { motion } from "framer-motion";

interface MouseGlowProps {
  x: number;
  y: number;
}

export function MouseGlow({ x, y }: MouseGlowProps) {
  return (
    <motion.div
      aria-hidden
      className="pointer-events-none fixed z-[1] h-72 w-72 rounded-full bg-cyan-400/10 blur-[80px]"
      animate={{ x: x - 144, y: y - 144 }}
      transition={{ type: "spring", damping: 25, stiffness: 120, mass: 0.2 }}
    />
  );
}

