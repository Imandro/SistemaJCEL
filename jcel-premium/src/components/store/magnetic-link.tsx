"use client";

import { useMagnetic } from "@/hooks/use-magnetic";
import { ReactNode, RefObject } from "react";

interface MagneticLinkProps {
  href: string;
  className: string;
  children: ReactNode;
}

export function MagneticLink({ href, className, children }: MagneticLinkProps) {
  const magnetic = useMagnetic();

  return (
    <a
      ref={magnetic.ref as RefObject<HTMLAnchorElement>}
      onMouseMove={magnetic.onMouseMove}
      onMouseLeave={magnetic.onMouseLeave}
      href={href}
      target="_blank"
      rel="noreferrer"
      className={`${className} inline-block transition-transform duration-200`}
    >
      {children}
    </a>
  );
}

