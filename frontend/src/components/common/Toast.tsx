import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, Info, XCircle } from "lucide-react";

export interface ToastMessage {
  id: number;
  tone: "success" | "error" | "info";
  text: string;
}

export function ToastHost({ toast, onDismiss }: { toast: ToastMessage | null; onDismiss: () => void }) {
  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-[60]">
      <AnimatePresence>
        {toast && (
          <motion.div
            key={toast.id}
            initial={{ opacity: 0, y: 12, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.96 }}
            transition={{ duration: 0.18 }}
            onClick={onDismiss}
            className="pointer-events-auto flex max-w-sm items-center gap-2.5 rounded-[10px] border border-[var(--border-strong)] bg-[var(--surface-elevated)] px-3.5 py-2.5 text-[12px] shadow-xl cursor-pointer"
          >
            {toast.tone === "success" && <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--healthy)]" />}
            {toast.tone === "error" && <XCircle className="h-4 w-4 shrink-0 text-[var(--danger)]" />}
            {toast.tone === "info" && <Info className="h-4 w-4 shrink-0 text-[var(--accent)]" />}
            <span className="text-[var(--text)]">{toast.text}</span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
