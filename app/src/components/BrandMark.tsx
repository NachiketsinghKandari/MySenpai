/**
 * The MySenpai brand mark: a marigold sprout on ink.
 *
 * It is inline rather than an <img> so the 28px brand bar, the 40px header, and
 * the PWA icon all draw the same geometry with no extra request. The flame is
 * the streak glyph (D11); it is not the brand.
 */
export function BrandMark({
  size = 28,
  className,
}: {
  size?: number;
  className?: string;
}) {
  return (
    <svg
      viewBox="0 0 64 64"
      width={size}
      height={size}
      className={className}
      role="img"
      aria-label="MySenpai"
      focusable="false"
    >
      <rect width="64" height="64" rx="14" fill="#17251F" />
      <path d="M32 52V33" stroke="#F6EFDF" strokeWidth="4" strokeLinecap="round" />
      <path d="M32 41C23.5 41 18 35 18 25.5 27.5 25.5 32 31.5 32 41Z" fill="#F6EFDF" />
      <path d="M32 34C32 24.5 37.5 18 47 18 47 27.5 41.5 34 32 34Z" fill="#F2B134" />
    </svg>
  );
}
