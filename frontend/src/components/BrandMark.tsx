import React from 'react';

interface BrandMarkProps {
  size?: 'sm' | 'md' | 'lg';
}

const SIZES = {
  sm: 'h-8 w-8 rounded-[10px]',
  md: 'h-9 w-9 rounded-[11px]',
  lg: 'h-12 w-12 rounded-[14px]',
};

/**
 * Iconic geometric STD AI GUARDIAN emblem — anodized shield + precision iris dot.
 * Recognizable at a glance in both light and dark modes.
 */
export const BrandMark: React.FC<BrandMarkProps> = ({ size = 'md' }) => (
  <div
    className={`relative flex shrink-0 items-center justify-center ${SIZES[size]}`}
    style={{
      background: 'linear-gradient(145deg, #1CC196 0%, #159D79 38%, #1497A6 75%, #21C6D7 100%)',
      boxShadow:
        '0 6px 18px -6px rgba(33, 198, 215, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.45), inset 0 -1px 0 rgba(16, 35, 63, 0.25)',
    }}
  >
    <svg
      viewBox="0 0 24 24"
      fill="none"
      className={size === 'lg' ? 'h-6 w-6' : 'h-[18px] w-[18px]'}
      aria-hidden="true"
    >
      <path
        d="M12 2.75L4.75 5.65V11.3C4.75 16.05 7.82 20.15 12 21.45C16.18 20.15 19.25 16.05 19.25 11.3V5.65L12 2.75Z"
        fill="#0B1424"
        fillOpacity="0.88"
        stroke="#FFFFFF"
        strokeOpacity="0.85"
        strokeWidth="1.2"
        strokeLinejoin="round"
      />
      <circle cx="12" cy="11.5" r="3" stroke="#21C6D7" strokeWidth="1.6" />
      <circle cx="12" cy="11.5" r="1.15" fill="#1CC196" />
    </svg>
  </div>
);
