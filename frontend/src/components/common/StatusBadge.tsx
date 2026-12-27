import { AlertTriangle, CheckCircle2, Clock, PauseCircle, XCircle } from "lucide-react";
import { Badge, type BadgeTone } from "../ui/primitives";

export function StatusDot({ status }: { status: string }) {
  const s = status.toLowerCase();
  const color =
    s === "healthy" || s === "success" || s === "ok" || s === "authorized" || s === "approved"
      ? "bg-[var(--healthy-dot)]"
      : s === "expired" || s === "warning" || s === "pending" || s === "blocked"
        ? "bg-[var(--warning-dot)]"
        : s === "error" || s === "revoked" || s === "denied"
          ? "bg-[var(--danger-dot)]"
          : "bg-[var(--disabled)]";
  return <span className={`inline-block h-2 w-2 rounded-full shrink-0 ${color}`} />;
}

export function StatusBadge({ status }: { status: string }) {
  const s = status.toLowerCase();
  if (s === "healthy" || s === "success" || s === "ok" || s === "approved" || s === "authorized") {
    return (
      <Badge tone="success">
        <CheckCircle2 className="h-3 w-3" /> {status}
      </Badge>
    );
  }
  if (s === "error" || s === "revoked" || s === "denied") {
    return (
      <Badge tone="danger">
        <XCircle className="h-3 w-3" /> {status}
      </Badge>
    );
  }
  if (s === "expired" || s === "warning" || s === "pending" || s === "blocked") {
    return (
      <Badge tone="warning">
        <AlertTriangle className="h-3 w-3" /> {status}
      </Badge>
    );
  }
  if (s === "disabled" || s === "consumed") {
    return (
      <Badge tone="neutral">
        <PauseCircle className="h-3 w-3" /> {status}
      </Badge>
    );
  }
  return (
    <Badge tone="info">
      <Clock className="h-3 w-3" /> {status}
    </Badge>
  );
}

export function RiskBadge({ risk }: { risk: string }) {
  const map: Record<string, BadgeTone> = {
    read: "success",
    write: "info",
    sensitive: "warning",
    destructive: "danger",
  };
  return <Badge tone={map[risk] ?? "neutral"}>{risk}</Badge>;
}

export function ImplementationBadge({ status, isMock }: { status: string; isMock?: boolean }) {
  if (isMock || status === "working_mock") return <Badge tone="mock">Demo</Badge>;
  if (status === "working_mcp") return <Badge tone="info">MCP</Badge>;
  if (status === "working_native") return <Badge tone="success">Available</Badge>;
  return <Badge tone="neutral">Planned</Badge>;
}
