import React from 'react';

interface BrandMarkProps {
  size?: 'sm' | 'md' | 'lg' | 'xl' | '2xl';
  className?: string;
}

const SIZES: Record<NonNullable<BrandMarkProps['size']>, string> = {
  sm: 'h-8 w-8',
  md: 'h-10 w-10',
  lg: 'h-14 w-14',
  xl: 'h-20 w-20',
  '2xl': 'h-24 w-24',
};

/**
 * Pure transparent PNG logo emblem (no white card or border wrapper).
 * Sourced from high-resolution master PNG (512x512 Retina export).
 */
export const BrandMark: React.FC<BrandMarkProps> = ({ size = 'md', className = '' }) => (
  <img
    src="/logo.png"
    alt="STD AI GUARDIAN Logo"
    className={`shrink-0 select-none object-contain drop-shadow-[0_8px_18px_rgba(0,0,0,0.32)] ${SIZES[size]} ${className}`}
    draggable={false}
  />
);
