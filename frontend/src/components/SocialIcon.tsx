import { Github, Globe, Instagram, Linkedin, Link2, Twitter, Youtube, type LucideIcon } from "lucide-react";

const MAP: Record<string, LucideIcon> = {
  github: Github,
  linkedin: Linkedin,
  instagram: Instagram,
  youtube: Youtube,
  x: Twitter,
  twitter: Twitter,
  website: Globe,
  other: Link2,
  globe: Globe,
};

export function SocialIcon({ name, size = 18 }: { name?: string; size?: number }) {
  const Icon = MAP[(name || "").toLowerCase()] || Globe;
  return <Icon size={size} aria-hidden="true" />;
}

export function platformLabel(name: string): string {
  const key = name.toLowerCase();
  if (key === "github") return "GitHub";
  if (key === "linkedin") return "LinkedIn";
  if (key === "instagram") return "Instagram";
  if (key === "youtube") return "YouTube";
  if (key === "x" || key === "twitter") return "X";
  if (key === "website") return "Website";
  return name.charAt(0).toUpperCase() + name.slice(1);
}
