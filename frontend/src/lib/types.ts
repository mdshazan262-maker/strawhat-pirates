export interface SiteSettings {
  team_name: string;
  tagline: string;
  welcome_kicker: string;
  welcome_headline: string;
  welcome_statement: string;
  primary_cta_label: string;
  logo_url: string;
  meta_title: string;
  meta_description: string;
  og_image_url: string;
  footer_text: string;
  contact_email: string;
  contact_phone: string;
  contact_notes: string;
  contact_form_enabled: boolean;
  updated_at?: string | null;
}

export interface TeamContent {
  who_title: string;
  who_body: string;
  mission_title: string;
  mission_body: string;
  how_we_work: string[];
  approach: string[];
  expectations: string[];
  updated_at?: string | null;
}

export interface SocialLink {
  id: string;
  platform: string;
  display_name: string;
  profile_url: string;
  icon: string;
  verification_status: string;
}

export interface PublicSite {
  settings: SiteSettings;
  team: TeamContent;
  socials: SocialLink[];
}

export interface MediaAsset {
  id: string;
  filename: string;
  original_name: string;
  url: string;
  thumbnail_url: string;
  media_type: "image" | "video";
  mime_type: string;
  size_bytes: number;
  width: number | null;
  height: number | null;
  title: string;
  alt_text: string;
  tags: string[];
  created_at?: string;
  updated_at?: string;
}

export interface MediaAssetWithUsage extends MediaAsset {
  usage?: MediaUsage[];
}

export interface MediaUsage {
  where: string;
  label: string;
  entity_id?: string;
}

export interface ServiceCategory {
  id: string;
  name: string;
  slug: string;
  short_description: string;
  description: string;
  icon: string;
  accent: string;
  image_url: string;
  sort_order: number;
  is_published: boolean;
  is_archived: boolean;
  service_count: number | null;
  services?: Service[];
  created_at?: string;
  updated_at?: string;
}

export interface Faq {
  question: string;
  answer: string;
}

export interface Technology {
  id: string;
  name: string;
  slug: string;
  category: string;
  icon: string;
  color: string;
  description: string;
  website_url: string;
  is_public: boolean;
  sort_order: number;
  project_count?: number;
  service_count?: number;
  created_at?: string;
  updated_at?: string;
}

export interface Service {
  id: string;
  category_id: string;
  category?: { id: string; name: string; slug: string; accent: string; icon: string } | null;
  name: string;
  slug: string;
  tagline: string;
  short_description: string;
  intro: string;
  what_is: string;
  what_we_can_build: string[];
  problems: string[];
  capabilities: string[];
  deliverables: string[];
  faqs: Faq[];
  icon: string;
  image_url: string;
  related_project_category_ids: string[];
  is_featured: boolean;
  sort_order: number;
  is_published: boolean;
  is_archived: boolean;
  meta_title: string;
  meta_description: string;
  technologies?: Technology[];
  technology_ids?: string[];
  related_services?: Service[];
  related_projects?: ProjectSummary[];
  created_at?: string;
  updated_at?: string;
}

export interface ServiceCategoryDetail {
  category: ServiceCategory;
  other_categories: ServiceCategory[];
}

export interface PackageService {
  id: string;
  name: string;
  slug: string;
  short_description: string;
  icon: string;
  is_optional: boolean;
  category_id: string;
}

export interface ComboPackage {
  id: string;
  title: string;
  slug: string;
  short_description: string;
  description: string;
  image_url: string;
  cta_label: string;
  cta_url: string;
  sort_order: number;
  is_published: boolean;
  is_archived: boolean;
  services: PackageService[];
  service_ids: string[];
  optional_service_ids: string[];
  created_at?: string;
  updated_at?: string;
}

export type ProjectState = "draft" | "published" | "unpublished" | "archived";
export type ProjectStatus = "completed" | "live" | "demo" | "personal" | "experimental" | "in_progress";

export interface ProjectCategory {
  id: string;
  name: string;
  slug: string;
  description: string;
  image_url: string;
  sort_order: number;
  is_published: boolean;
  is_archived: boolean;
  project_count: number;
  all_project_count?: number;
  created_at?: string;
  updated_at?: string;
}

export interface ProjectSummary {
  id: string;
  title: string;
  slug: string;
  short_description: string;
  category: { id: string; name: string; slug: string; accent?: string } | null;
  category_id: string;
  status: ProjectStatus;
  publication_state: ProjectState;
  is_featured: boolean;
  cover: MediaAsset | null;
  working_hours: number | null;
  hours_type: "recorded" | "estimated";
  calendar_days: number | null;
  start_date: string | null;
  completion_date: string | null;
  published_at: string | null;
  created_at?: string;
  updated_at?: string;
  related_projects?: ProjectSummary[];
}

export interface ProjectGalleryItem {
  id: string;
  media_id: string;
  caption: string;
  alt_text: string;
  sort_order: number;
  media: MediaAsset;
}

export interface ProjectLink {
  id?: string;
  label: string;
  url: string;
  link_type: "live" | "source" | "demo" | "other";
  sort_order?: number;
  is_approved: boolean;
}

export interface ProjectFeature {
  title: string;
  description: string;
}

export interface ProjectDetail extends ProjectSummary {
  overview: string;
  objectives: string[];
  challenge: string;
  solution: string;
  features: ProjectFeature[];
  outcome: string;
  development_notes: string;
  gallery: ProjectGalleryItem[];
  gallery_media_ids: string[];
  technologies: Technology[];
  technology_ids: string[];
  links: ProjectLink[];
  related_projects: ProjectSummary[];
}

export interface Testimonial {
  id: string;
  client_name: string;
  client_role: string;
  company: string;
  quote: string;
  project_id: string | null;
  project: { id: string; title: string; slug: string } | null;
  avatar_url: string;
  is_approved: boolean;
  is_published: boolean;
  is_archived: boolean;
  sort_order: number;
  created_at?: string;
  updated_at?: string;
}

export interface PortfolioResponse {
  site_total: number;
  featured: ProjectSummary[];
  categories: ProjectCategory[];
  projects: ProjectSummary[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
  query: {
    q: string;
    category: string;
    status: string;
    featured: boolean;
    sort: string;
  };
}

export interface AdminUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  last_login_at?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface Inquiry {
  id: string;
  name: string;
  email: string;
  company: string;
  service_interest: string;
  project_description: string;
  preferred_contact_method: string;
  status: "new" | "reviewing" | "responded" | "archived" | "spam";
  admin_notes: string;
  source_page: string;
  created_at: string;
  updated_at?: string;
}

export interface PlatformProfile {
  id: string;
  platform: string;
  display_name: string;
  profile_url: string;
  icon: string;
  connection_method: "manual" | "oauth";
  connection_status: string;
  verification_status: string;
  is_public: boolean;
  is_approved: boolean;
  sort_order: number;
  external_account_id: string;
  external_username: string;
  oauth_scopes: string;
  token_expires_at: string | null;
  token_expired: boolean;
  has_access_token: boolean;
  last_synced_at: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface Revision {
  id: string;
  entity_type: string;
  entity_id: string;
  entity_label: string;
  changed_by: string | null;
  changed_by_name: string;
  change_type: string;
  summary: string;
  has_previous: boolean;
  created_at: string;
  previous_data?: Record<string, unknown> | null;
  current_data?: Record<string, unknown> | null;
}

export interface ActivityItem {
  id: string;
  user_id?: string | null;
  user_email?: string | null;
  user_name?: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  summary: string;
  metadata: Record<string, unknown>;
  ip_address?: string | null;
  created_at: string;
}

export interface Backup {
  id: string;
  filename: string;
  size_bytes: number;
  checksum_sha256: string;
  includes_media: boolean;
  status: "creating" | "verified" | "failed";
  note: string;
  created_by: string | null;
  created_by_name: string;
  created_at: string;
}

export interface Overview {
  counts: Record<string, number>;
  latest_backup: Backup | null;
  recent_inquiries: Inquiry[];
  recent_activity: ActivityItem[];
  recent_revisions: Revision[];
  recent_projects: ProjectSummary[];
}

export interface FieldError {
  field: string;
  message: string;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}
