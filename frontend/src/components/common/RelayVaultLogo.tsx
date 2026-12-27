import { cn } from "../../lib/utils";

/** Hexagonal RelayVault emblem from the Stitch design system. */
export function RelayVaultLogo({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" className={cn("shrink-0", className)} aria-hidden="true">
      <path
        d="M12 3L20 7.5V16.5L12 21L4 16.5V7.5L12 3Z"
        stroke="var(--accent-secondary)"
        strokeWidth="1.85"
        strokeLinejoin="round"
      />
      <circle cx="12" cy="12" r="2.5" fill="var(--accent-secondary)" />
      <path
        d="M12 3V9.5M20 7.5L14.2 10.8M4 7.5L9.8 10.8"
        stroke="var(--accent-secondary)"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
    </svg>
  );
}
