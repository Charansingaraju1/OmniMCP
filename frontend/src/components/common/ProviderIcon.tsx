import {
  BookOpen,
  Briefcase,
  Calendar,
  CheckSquare,
  Cloud,
  FileSpreadsheet,
  FileText,
  FolderGit2,
  HardDrive,
  Mail,
  MessageCircle,
  MessageSquare,
  Plug,
  Send,
  Server,
  Triangle,
  Wallet,
  Youtube,
  Zap,
} from "lucide-react";

export function ProviderIcon({ providerId, className = "h-4 w-4" }: { providerId: string; className?: string }) {
  const id = providerId.toLowerCase();
  if (id.includes("gmail") || id.includes("outlook")) return <Mail className={className} />;
  if (id.includes("drive") || id.includes("onedrive")) return <HardDrive className={className} />;
  if (id.includes("sheets")) return <FileSpreadsheet className={className} />;
  if (id.includes("docs")) return <FileText className={className} />;
  if (id.includes("tasks")) return <CheckSquare className={className} />;
  if (id.includes("calendar")) return <Calendar className={className} />;
  if (id.includes("github")) return <FolderGit2 className={className} />;
  if (id.includes("vercel")) return <Triangle className={className} />;
  if (id.includes("cloudflare")) return <Cloud className={className} />;
  if (id.includes("youtube")) return <Youtube className={className} />;
  if (id.includes("zapier")) return <Zap className={className} />;
  if (id.includes("slack")) return <MessageSquare className={className} />;
  if (id.includes("discord")) return <MessageCircle className={className} />;
  if (id.includes("telegram")) return <Send className={className} />;
  if (id.includes("linkedin")) return <Briefcase className={className} />;
  if (id.includes("obsidian")) return <BookOpen className={className} />;
  if (id.includes("expense") || id.includes("finance")) return <Wallet className={className} />;
  if (id.includes("custom_mcp") || id.includes("affiliate")) return <Server className={className} />;
  if (id.includes("notion")) return <FileText className={className} />;
  return <Plug className={className} />;
}
