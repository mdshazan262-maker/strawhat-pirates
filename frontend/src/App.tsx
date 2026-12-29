import { BrowserRouter, Route, Routes } from "react-router-dom";
import { IntroProvider } from "./lib/intro";
import { AuthProvider } from "./lib/auth";
import { ToastProvider } from "./lib/toast";
import { PublicLayout } from "./components/PublicLayout";
import { AdminLayout } from "./components/admin/AdminLayout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { WelcomePage } from "./pages/public/WelcomePage";
import { AboutTeamPage } from "./pages/public/AboutTeamPage";
import { AboutServicesPage } from "./pages/public/AboutServicesPage";
import { ServiceCategoryPage } from "./pages/public/ServiceCategoryPage";
import { ServiceDetailPage } from "./pages/public/ServiceDetailPage";
import { PortfolioPage } from "./pages/public/PortfolioPage";
import { ProjectDetailPage } from "./pages/public/ProjectDetailPage";
import { ContactPage } from "./pages/public/ContactPage";
import { PublicNotFoundPage } from "./pages/PublicNotFoundPage";
import { LoginPage } from "./pages/admin/LoginPage";
import { GoogleCallbackPage } from "./pages/auth/GoogleCallbackPage";
import { DashboardPage } from "./pages/admin/DashboardPage";
import { SitePage } from "./pages/admin/SitePage";
import { TeamPage } from "./pages/admin/TeamPage";
import { ServicesPage } from "./pages/admin/ServicesPage";
import { ServiceEditorPage } from "./pages/admin/ServiceEditorPage";
import { PackagesPage } from "./pages/admin/PackagesPage";
import { PackageEditorPage } from "./pages/admin/PackageEditorPage";
import { ProjectsPage } from "./pages/admin/ProjectsPage";
import { ProjectEditorPage } from "./pages/admin/ProjectEditorPage";
import { ProjectPreviewPage } from "./pages/admin/ProjectPreviewPage";
import { ProjectCategoriesPage } from "./pages/admin/ProjectCategoriesPage";
import { MediaPage } from "./pages/admin/MediaPage";
import { TechnologiesPage } from "./pages/admin/TechnologiesPage";
import { TestimonialsPage } from "./pages/admin/TestimonialsPage";
import { InquiriesPage } from "./pages/admin/InquiriesPage";
import { PlatformsPage } from "./pages/admin/PlatformsPage";
import { RevisionsPage } from "./pages/admin/RevisionsPage";
import { RevisionsDetailPage } from "./pages/admin/RevisionsDetailPage";
import { ActivityPage } from "./pages/admin/ActivityPage";
import { BackupsPage } from "./pages/admin/BackupsPage";
import { AccountPage } from "./pages/admin/AccountPage";
import { AdminUsersPage } from "./pages/admin/AdminUsersPage";
import { AdminNotFoundPage } from "./pages/admin/AdminNotFoundPage";

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <IntroProvider>
            <Routes>
              <Route path="/admin/login" element={<LoginPage />} />
              <Route path="/auth/google/callback" element={<GoogleCallbackPage />} />
              <Route path="/" element={<PublicLayout />}>
                <Route index element={<WelcomePage />} />
                <Route path="about-team" element={<AboutTeamPage />} />
                <Route path="about" element={<AboutTeamPage />} />
                <Route path="about-services" element={<AboutServicesPage />} />
                <Route path="services" element={<AboutServicesPage />} />
                <Route path="services/category/:slug" element={<ServiceCategoryPage />} />
                <Route path="services/:slug" element={<ServiceDetailPage />} />
                <Route path="portfolio" element={<PortfolioPage />} />
                <Route path="projects/:slug" element={<ProjectDetailPage />} />
                <Route path="contact" element={<ContactPage />} />
                <Route path="*" element={<PublicNotFoundPage />} />
              </Route>
              <Route path="/admin" element={<ProtectedRoute><AdminLayout /></ProtectedRoute>}>
                <Route index element={<DashboardPage />} />
                <Route path="site" element={<SitePage />} />
                <Route path="team" element={<TeamPage />} />
                <Route path="services" element={<ServicesPage />} />
                <Route path="services/new" element={<ServiceEditorPage />} />
                <Route path="services/:id/edit" element={<ServiceEditorPage />} />
                <Route path="packages" element={<PackagesPage />} />
                <Route path="packages/new" element={<PackageEditorPage />} />
                <Route path="packages/:id/edit" element={<PackageEditorPage />} />
                <Route path="projects" element={<ProjectsPage />} />
                <Route path="projects/new" element={<ProjectEditorPage />} />
                <Route path="projects/:id/edit" element={<ProjectEditorPage />} />
                <Route path="projects/:id/preview" element={<ProjectPreviewPage />} />
                <Route path="project-categories" element={<ProjectCategoriesPage />} />
                <Route path="media" element={<MediaPage />} />
                <Route path="technologies" element={<TechnologiesPage />} />
                <Route path="testimonials" element={<TestimonialsPage />} />
                <Route path="inquiries" element={<InquiriesPage />} />
                <Route path="platforms" element={<PlatformsPage />} />
                <Route path="revisions" element={<RevisionsPage />} />
                <Route path="revisions/:id" element={<RevisionsDetailPage />} />
                <Route path="activity" element={<ActivityPage />} />
                <Route path="backups" element={<BackupsPage />} />
                <Route path="account" element={<AccountPage />} />
                <Route path="users" element={<AdminUsersPage />} />
                <Route path="*" element={<AdminNotFoundPage />} />
              </Route>
            </Routes>
          </IntroProvider>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}
