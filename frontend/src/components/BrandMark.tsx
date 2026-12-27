import React from 'react';

interface BrandMarkProps {
  size?: 'sm' | 'md' | 'lg';
}

const CONTAINER_SIZES = {
  sm: 'h-8 w-8 rounded-[10px] p-1',
  md: 'h-9 w-9 rounded-[11px] p-1',
  lg: 'h-12 w-12 rounded-[14px] p-1.5',
};

/**
 * STD AI GUARDIAN logo emblem sourced from stdprod.com/images/Korn.ico.
 * Framed in a clean frosted squircle so the dark-ring & crimson K mark reads sharply
 * on both the dark sidebar and light login surfaces.
 */
export const BrandMark: React.FC<BrandMarkProps> = ({ size = 'md' }) => (
  <div
    className={`relative flex shrink-0 items-center justify-center bg-white ring-1 ring-white/40 ${CONTAINER_SIZES[size]}`}
    style={{
      boxShadow:
        '0 6px 18px -6px rgba(11, 20, 36, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.9)',
    }}
  >
    <img
      src="/logo.png"
      alt="STD AI GUARDIAN Logo"
      className="h-full w-full object-contain"
    />
  </div>
);
