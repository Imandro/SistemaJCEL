"use client";

import { useCallback, useRef } from "react";

export function useMagnetic(strength = 14) {
  const ref = useRef<HTMLButtonElement | HTMLAnchorElement | null>(null);

  const onMouseMove = useCallback(
    (event: React.MouseEvent<HTMLElement>) => {
      if (!ref.current) return;
      const rect = ref.current.getBoundingClientRect();
      const x = event.clientX - rect.left - rect.width / 2;
      const y = event.clientY - rect.top - rect.height / 2;
      ref.current.style.transform = `translate(${x / strength}px, ${y / strength}px)`;
    },
    [strength]
  );

  const onMouseLeave = useCallback(() => {
    if (!ref.current) return;
    ref.current.style.transform = "translate(0px, 0px)";
  }, []);

  return { ref, onMouseMove, onMouseLeave };
}

