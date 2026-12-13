/**
 * The MySenpai brand mark: main's flame asset on ink.
 *
 * It is inline rather than an <img> so the 28px brand bar, the 40px header, and
 * the PWA icon all draw the same geometry with no extra request. Restored from
 * main's favicon at owner request (13 Dec 2026, D2 amended); the same flame is
 * the streak glyph (D11).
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
      <rect width="64" height="64" rx="14" fill="#17251f" />
      <path d="M32 10c4 11 15 16 15 28a15 15 0 0 1-30 0c0-12 11-17 15-28Z" fill="#e0a63c" />
      <path d="M32 28c2 5 7 8 7 13a7 7 0 0 1-14 0c0-5 5-8 7-13Z" fill="#f3ebdc" />
      <path
        d="M12 48c6 4 13 6 20 6s14-2 20-6"
        fill="none"
        stroke="#f3ebdc"
        strokeWidth="3"
        strokeLinecap="round"
      />
    </svg>
  );
}
