import React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { cn } from "../../lib/utils";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "outline";
  size?: "sm" | "md" | "icon";
}

export function Button({
  variant = "secondary",
  size = "md",
  className,
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex items-center justify-center gap-1.5 rounded-[8px] font-medium transition-all duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--accent)] disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer whitespace-nowrap",
        variant === "primary" &&
          "bg-[var(--accent)] text-[var(--accent-fg)] border border-transparent hover:bg-[var(--accent-hover)] shadow-sm",
        variant === "secondary" &&
          "bg-[var(--surface-muted)] text-[var(--text)] border border-[var(--border)] hover:border-[var(--border-strong)]",
        variant === "outline" &&
          "bg-transparent text-[var(--text)] border border-[var(--border-strong)] hover:bg-[var(--surface-muted)]",
        variant === "ghost" &&
          "bg-transparent text-[var(--text-muted)] hover:text-[var(--text)] hover:bg-[var(--surface-muted)]/70",
        /* Explicitly styled destructive action so dark crimson branding never obscures danger */
        variant === "danger" &&
          "bg-transparent text-[var(--danger)] border border-dashed border-[var(--danger)]/60 hover:bg-[var(--danger-bg)]",
        size === "sm" && "px-2.5 py-1.5 text-[12px] leading-4",
        size === "md" && "px-3.5 py-2 text-[13px] leading-[18px]",
        size === "icon" && "p-1.5 text-sm",
        className
      )}
      {...props}
    />
  );
}

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rv-card", className)} {...props} />;
}

export type BadgeTone = "neutral" | "success" | "warning" | "danger" | "info" | "mock";

export function Badge({
  tone = "neutral",
  className,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium border whitespace-nowrap leading-[14px]",
        tone === "neutral" && "bg-[var(--disabled-bg)] text-[var(--text-muted)] border-[var(--border)]",
        tone === "success" && "bg-[var(--healthy-bg)] text-[var(--healthy)] border-[var(--healthy)]/25",
        tone === "warning" && "bg-[var(--warning-bg)] text-[var(--warning)] border-[var(--warning)]/25",
        tone === "danger" && "bg-[var(--danger-bg)] text-[var(--danger)] border-[var(--danger)]/30",
        tone === "info" && "bg-[var(--accent-soft)] text-[var(--accent-ink)] border-[var(--accent)]/25",
        tone === "mock" && "bg-[var(--accent-soft)] text-[var(--accent-ink)] border-[var(--accent)]/25",
        className
      )}
      {...props}
    />
  );
}

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "w-full rounded-[8px] border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-[13px] text-[var(--text)] placeholder:text-[var(--text-muted)] transition-colors focus:border-[var(--accent)] focus:outline-none focus:ring-1 focus:ring-[var(--accent)]",
        className
      )}
      {...props}
    />
  );
}

export function Textarea({ className, ...props }: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(
        "w-full rounded-[8px] border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-[12px] leading-[18px] text-[var(--text)] placeholder:text-[var(--text-muted)] font-mono transition-colors focus:border-[var(--accent)] focus:outline-none focus:ring-1 focus:ring-[var(--accent)]",
        className
      )}
      {...props}
    />
  );
}

export function Select({ className, ...props }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "w-full rounded-[8px] border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-[13px] text-[var(--text)] transition-colors focus:border-[var(--accent)] focus:outline-none focus:ring-1 focus:ring-[var(--accent)]",
        className
      )}
      {...props}
    />
  );
}

export function Dialog({
  open,
  title,
  description,
  onClose,
  size = "md",
  children,
}: {
  open: boolean;
  title: string;
  description?: string;
  onClose: () => void;
  size?: "md" | "lg";
  children: React.ReactNode;
}) {
  React.useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          key="dialog-backdrop"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.16 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-[2px]"
          role="dialog"
          aria-modal="true"
          aria-label={title}
          onClick={(e) => {
            if (e.target === e.currentTarget) onClose();
          }}
        >
          <motion.div
            key="dialog-panel"
            initial={{ opacity: 0, scale: 0.97, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.98, y: 4 }}
            transition={{ duration: 0.2, ease: [0.2, 0, 0, 1] }}
            className={cn(
              "w-full max-h-[90vh] overflow-y-auto rounded-[14px] border border-[var(--border-strong)] bg-[var(--surface-elevated)] shadow-2xl",
              size === "lg" ? "max-w-2xl" : "max-w-xl"
            )}
          >
            <div className="flex items-start justify-between border-b border-[var(--border)] px-5 py-4">
              <div>
                <h2 className="text-[16px] font-semibold tracking-[-0.015em]">{title}</h2>
                {description && <p className="mt-0.5 text-[12px] text-[var(--text-muted)]">{description}</p>}
              </div>
              <Button variant="ghost" size="icon" aria-label="Close modal" onClick={onClose}>
                ✕
              </Button>
            </div>
            <div className="p-5">{children}</div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
