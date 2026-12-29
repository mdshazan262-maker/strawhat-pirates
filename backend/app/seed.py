from __future__ import annotations

from typing import Any

from app.db import j, new_id, utcnow
from app.security import hash_password

INITIAL_WHO = (
    "Strawhat Pirates is a collaborative two-person development team bringing together "
    "full-stack development, AI engineering, automation, integrations and creative production.\n\n"
    "Built on a strong friendship and shared technical understanding, we work together as equal "
    "partners, combining our skills and ideas to develop practical digital solutions.\n\n"
    "We approach our projects through joint planning, shared responsibilities and coordinated "
    "execution.\n\n"
    "Our focus goes beyond simply building what is requested. We aim to understand the "
    "requirements behind an idea and explore solutions that serve a genuine purpose."
)

INITIAL_MISSION = (
    "Our mission is to help startups, businesses and agencies transform ideas and operational "
    "challenges into practical digital solutions.\n\n"
    "A business may initially approach us for a website, but its broader requirements could involve "
    "customer communication, AI-powered support, automation, application development or promotional "
    "content.\n\n"
    "We aim to understand the wider challenge and explore suitable combinations of services."
)

HOW_WE_WORK = [
    "We understand project requirements together.",
    "We jointly plan the development approach.",
    "We share technical responsibilities.",
    "We coordinate development and problem-solving.",
    "We review the completed work.",
    "We communicate relevant progress and delivery information.",
]

APPROACH = [
    "Understand the Requirement",
    "Identify the Challenge",
    "Plan the Solution",
    "Develop and Integrate",
    "Test and Improve",
    "Deliver the Agreed Work",
]

EXPECTATIONS = [
    "Clear project discussions.",
    "A solution based on the agreed scope.",
    "Transparent communication.",
    "Clear development records where available.",
    "Relevant demonstrations and deliverables.",
    "An opportunity to review completed work.",
]


def _service(
    *,
    category_id: str,
    name: str,
    slug: str,
    icon: str,
    tagline: str,
    short_description: str,
    intro: str,
    what_is: str,
    what_we_can_build: list[str],
    problems: list[str],
    capabilities: list[str],
    deliverables: list[str],
    faqs: list[dict[str, str]],
    sort_order: int,
    featured: bool = False,
) -> dict[str, Any]:
    now = utcnow()
    return {
        "id": new_id(),
        "category_id": category_id,
        "name": name,
        "slug": slug,
        "tagline": tagline,
        "short_description": short_description,
        "intro": intro,
        "what_is": what_is,
        "what_we_can_build": what_we_can_build,
        "problems": problems,
        "capabilities": capabilities,
        "deliverables": deliverables,
        "faqs": faqs,
        "icon": icon,
        "image_url": "",
        "related_project_category_ids": [],
        "is_featured": 1 if featured else 0,
        "sort_order": sort_order,
        "is_published": 1,
        "is_archived": 0,
        "meta_title": f"{name} — Strawhat Pirates",
        "meta_description": short_description,
        "created_at": now,
        "updated_at": now,
    }


def _seed_content(db) -> None:
    now = utcnow()
    existing = db.execute("SELECT id FROM site_settings WHERE id = 1").fetchone()
    if not existing:
        db.execute(
            """
            INSERT INTO site_settings (
                id, team_name, tagline, welcome_kicker, welcome_headline, welcome_statement,
                primary_cta_label, logo_media_id, logo_url, meta_title, meta_description,
                og_image_url, footer_text, contact_email, contact_phone, contact_notes,
                contact_form_enabled, updated_by, updated_at
            ) VALUES (1, ?, ?, ?, ?, ?, ?, NULL, '', ?, ?, '', ?, '', '', '', 1, NULL, ?)
            """,
            (
                "Strawhat Pirates",
                "WE BUILD. WE AUTOMATE. WE CREATE.",
                "WELCOME TO STRAWHAT PIRATES",
                "We turn ambitious ideas into intelligent digital experiences.",
                "We turn ideas into digital experiences through software development, intelligent "
                "automation and creative technology.",
                "DISCOVER OUR TEAM",
                "Strawhat Pirates — Software Development, AI & Creative Technology",
                "A collaborative two-person development team building websites, web applications, "
                "AI-powered solutions, automation and creative production for startups, businesses "
                "and agencies.",
                "Strawhat Pirates — Two developers. One shared vision. We build. We automate. We create.",
                now,
            ),
        )

    if not db.execute("SELECT id FROM team_content WHERE id = 1").fetchone():
        db.execute(
            """
            INSERT INTO team_content (
                id, who_title, who_body, mission_title, mission_body,
                how_we_work, approach, expectations, updated_by, updated_at
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
            """,
            (
                "Two Developers. One Shared Vision.",
                INITIAL_WHO,
                "Technology Should Solve Real Problems.",
                INITIAL_MISSION,
                j(HOW_WE_WORK),
                j(APPROACH),
                j(EXPECTATIONS),
                now,
            ),
        )

    if db.execute("SELECT COUNT(*) AS c FROM service_categories").fetchone()["c"] > 0:
        return

    category_rows = [
        {
            "id": new_id(),
            "name": "Software Development",
            "slug": "software-development",
            "short_description": "Websites and complete web applications built around business goals, brand requirements and user needs.",
            "description": "We design and develop websites and web applications — from focused landing pages to complete full-stack products that connect interfaces, backend logic, databases and third-party services.",
            "icon": "code-2",
            "accent": "violet",
            "sort_order": 0,
        },
        {
            "id": new_id(),
            "name": "AI & Automation Solutions",
            "slug": "ai-automation",
            "short_description": "Custom AI solutions based on project requirements, built to make suitable applications and processes more intelligent and connected.",
            "description": "We explore and develop AI-powered solutions, custom integrations and automation workflows according to the specific requirements of a project. Our objective is to make suitable applications and business processes more intelligent, connected and efficient.",
            "icon": "sparkles",
            "accent": "cyan",
            "sort_order": 1,
        },
        {
            "id": new_id(),
            "name": "Creative & Visual Production",
            "slug": "creative-production",
            "short_description": "Video editing, 3D motion graphics, advertisement editing and product promotional videos.",
            "description": "Creative production that communicates product features, brand messages and key ideas through edited video, 3D motion graphics and promotional content.",
            "icon": "clapperboard",
            "accent": "magenta",
            "sort_order": 2,
        },
    ]
    for cat in category_rows:
        db.execute(
            """
            INSERT INTO service_categories
                (id, name, slug, short_description, description, icon, accent, image_url,
                 sort_order, is_published, is_archived, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, '', ?, 1, 0, ?, ?)
            """,
            (
                cat["id"], cat["name"], cat["slug"], cat["short_description"], cat["description"],
                cat["icon"], cat["accent"], cat["sort_order"], now, now,
            ),
        )

    software, ai, creative = [c["id"] for c in category_rows]

    services = [
        _service(
            category_id=software,
            name="Web Development",
            slug="web-development",
            icon="monitor-smartphone",
            tagline="Business-focused websites, designed and developed around your goals.",
            short_description="We design and develop websites based on business goals, brand requirements and user needs.",
            intro="A website should do more than look good. We build responsive, content-driven websites that present an organisation clearly, guide visitors to the right information and give them a direct way to get in touch.",
            what_is="Web development covers the planning, interface development and supporting structure needed to launch a professional website. The scope can stay focused on a single landing page or expand into a multi-page, content-managed experience.",
            what_we_can_build=[
                "Business Websites", "Landing Pages", "Portfolio Websites", "Service Websites",
                "Product Websites", "Responsive Websites", "Interactive Web Experiences",
                "Content-Based Websites",
            ],
            problems=[
                "Presenting a business or service clearly online",
                "Replacing an outdated or hard-to-navigate website",
                "Launching a focused landing page for a specific offer",
                "Making a product or portfolio easy to explore on any screen",
                "Giving visitors a clear path to enquire",
            ],
            capabilities=[
                "Responsive interface development",
                "Accessible, semantic page structure",
                "Reusable sections and components",
                "Contact and enquiry form integration",
                "On-page metadata and sharing setup",
                "Performance-minded frontend delivery",
            ],
            deliverables=[
                "Responsive website or landing page",
                "Reusable page sections and components",
                "Contact or enquiry form integration",
                "Basic metadata and sharing setup",
                "Deployment-ready frontend build",
                "Handover notes for the agreed scope",
            ],
            faqs=[
                {"question": "Can you redesign an existing website?", "answer": "Yes. We review the current structure and content, then propose whether a focused refresh or a full rebuild is more appropriate for the agreed goals."},
                {"question": "Will the website work on mobile?", "answer": "Yes. Layouts are designed mobile-first and checked across small phones, tablets and desktop screens."},
                {"question": "Can the website be updated later?", "answer": "A content management setup can be included when it is part of the agreed scope, so content can be updated without changing code."},
            ],
            sort_order=0,
            featured=True,
        ),
        _service(
            category_id=software,
            name="Full-Stack Web Development",
            slug="full-stack-web-development",
            icon="layers",
            tagline="Complete web applications — interface, backend, database and integrations.",
            short_description="We develop complete web applications by connecting frontend interfaces, backend logic, databases and integrations.",
            intro="From dynamic user interfaces to secure backend services, we bring the layers of a web application together into one coordinated product that is built around real workflows.",
            what_is="Full-stack web development connects the part of an application people see with the logic, data and services that make it work. We plan the frontend, backend, database and integrations together so the final product behaves as one coherent system.",
            what_we_can_build=[
                "Frontend Development", "Backend Development", "Database Integration",
                "API Development", "Authentication and Authorization",
                "Dynamic Application Features", "User Dashboards", "Third-Party Integrations",
                "Custom Application Workflows",
            ],
            problems=[
                "Turning a product idea into a working web application",
                "Connecting separate tools and data into one workflow",
                "Giving users secure access to a dashboard or application",
                "Replacing manual processes with structured digital workflows",
                "Adding dynamic features to an existing web presence",
            ],
            capabilities=[
                "Frontend application development",
                "Backend APIs and business logic",
                "Relational database design and queries",
                "Authentication and role-based access",
                "Third-party API and service integrations",
                "Custom dashboards and application workflows",
            ],
            deliverables=[
                "Application interface and user flows",
                "Backend API and business logic",
                "Database schema and migrations",
                "Authentication and access control where required",
                "Third-party integrations within the agreed scope",
                "Deployment and environment configuration",
            ],
            faqs=[
                {"question": "Can you work with an existing application?", "answer": "Yes, after reviewing the codebase and architecture we can recommend whether extending the current system or rebuilding specific parts is the safer path."},
                {"question": "Do you build APIs for mobile apps?", "answer": "Yes. Backend APIs can be structured to serve web and mobile clients when that is part of the project requirements."},
                {"question": "How is the database chosen?", "answer": "The database is selected from the actual data relationships, query needs and deployment constraints of the project."},
            ],
            sort_order=1,
            featured=True,
        ),
        _service(
            category_id=ai,
            name="AI Automation",
            slug="ai-automation",
            icon="workflow",
            tagline="Connected workflows that reduce repetitive manual work.",
            short_description="We design automation workflows that connect applications and move routine tasks forward with less manual effort.",
            intro="Repetitive steps slow teams down and introduce avoidable mistakes. We map an existing process, identify where automation fits and build connected workflows around the tools already in use.",
            what_is="AI automation combines workflow logic with AI capabilities where they add value. The objective is not to automate everything, but to make specific, repetitive or delay-prone steps more consistent and connected.",
            what_we_can_build=[
                "Repetitive Workflow Automation", "Business Process Automation",
                "Customer Communication Workflows", "Automated Notifications",
                "Connected Application Workflows", "Custom Automation Pipelines",
            ],
            problems=[
                "Repeating the same manual steps across multiple tools",
                "Losing time copying information between applications",
                "Delayed notifications and hand-offs inside a process",
                "Inconsistent handling of routine customer communication",
                "Processes that depend on someone remembering every step",
            ],
            capabilities=[
                "Workflow mapping and opportunity review",
                "API connections between approved tools",
                "Trigger-based automation pipelines",
                "Automated notifications and hand-off steps",
                "AI-assisted classification or drafting where suitable",
                "Failure handling and execution records",
            ],
            deliverables=[
                "Workflow map and automation plan",
                "Configured automation pipelines",
                "Notification and hand-off steps",
                "Connections between agreed applications",
                "Execution logging for the agreed workflow",
                "Handover documentation",
            ],
            faqs=[
                {"question": "Does every automation need AI?", "answer": "No. Some workflows are better solved with reliable rule-based logic. AI is added only where it genuinely improves a step."},
                {"question": "Can you connect tools we already use?", "answer": "Yes, when those tools provide a suitable API or approved integration path. We review access and limitations before committing to the workflow."},
                {"question": "What happens when an automated step fails?", "answer": "The agreed workflow includes failure handling, notifications and a record of what happened so the issue can be reviewed."},
            ],
            sort_order=2,
            featured=True,
        ),
        _service(
            category_id=ai,
            name="AI Integration",
            slug="ai-integration",
            icon="plug-zap",
            tagline="Bring AI capabilities into the applications people already use.",
            short_description="We integrate AI-powered features and API services into applications and workflows where they serve a clear purpose.",
            intro="AI becomes useful when it is connected to the right context and placed inside a real workflow. We integrate AI services into web applications, dashboards and internal tools with clear boundaries and fallback behaviour.",
            what_is="AI integration is the work of connecting AI models and services to an existing or new application. It includes designing the interaction, preparing inputs, handling responses and making sure the feature fits naturally into the product.",
            what_we_can_build=[
                "AI-powered Application Features", "AI API Integrations", "Intelligent Data Processing",
                "AI-enabled User Experiences", "Custom Application Integrations",
                "AI-assisted Workflows",
            ],
            problems=[
                "Adding an AI assistant or generation feature to an existing app",
                "Processing unstructured text or documents at scale",
                "Reducing manual effort in repetitive content or data tasks",
                "Making internal knowledge easier to search and use",
                "Testing whether an AI feature is practical before committing further",
            ],
            capabilities=[
                "AI provider and API integration",
                "Prompt and context design for the agreed use case",
                "Structured handling of AI responses",
                "Document and text processing pipelines",
                "Provider configuration kept server-side",
                "Graceful error and fallback states",
            ],
            deliverables=[
                "Integrated AI feature within the agreed application",
                "Server-side API connection and configuration",
                "Prompt and response handling logic",
                "User-facing loading and error states",
                "Basic usage and handover notes",
                "Environment configuration guidance",
            ],
            faqs=[
                {"question": "Which AI providers do you work with?", "answer": "The provider is selected from the project's requirements, budget, data constraints and available APIs. The integration layer is kept replaceable where practical."},
                {"question": "Will API keys be exposed in the browser?", "answer": "No. Provider keys are stored as server-side environment variables or encrypted settings and are never sent to the browser."},
                {"question": "Can AI output be wrong?", "answer": "Yes. AI output can be inaccurate or incomplete, so we design review steps, guardrails and clear user messaging for the agreed use case."},
            ],
            sort_order=3,
            featured=True,
        ),
        _service(
            category_id=ai,
            name="AI Chatbot Development",
            slug="ai-chatbot-development",
            icon="message-square-text",
            tagline="Conversational assistants grounded in your business information.",
            short_description="We build website and application chatbots that help visitors find information and understand the next step.",
            intro="A useful chatbot starts with a narrow purpose and reliable source material. We design conversational experiences for websites and applications that answer questions from approved information and hand over to a human when needed.",
            what_is="AI chatbot development covers conversation design, knowledge preparation, AI integration and the interface where the chat lives. It can be a focused website assistant or a chat layer inside an existing application.",
            what_we_can_build=[
                "Website Chatbots", "AI Customer Assistants", "Knowledge-Based Assistants",
                "Business Information Chatbots", "Application-Integrated Chat Interfaces",
            ],
            problems=[
                "Answering common visitor questions outside business hours",
                "Helping users navigate a large set of services or information",
                "Reducing repetitive first-line support questions",
                "Guiding visitors towards the right enquiry or next step",
                "Making internal documentation easier to ask questions about",
            ],
            capabilities=[
                "Conversation flow design for the agreed purpose",
                "Knowledge base preparation and chunking",
                "Retrieval-grounded answers from approved content",
                "Chat interface integrated into a website or application",
                "Suggested questions and handover to contact",
                "Server-side provider and conversation handling",
            ],
            deliverables=[
                "Configured chatbot for the agreed use case",
                "Prepared and approved knowledge source",
                "Embedded chat interface",
                "Conversation and fallback rules",
                "Handover path to the enquiry form or team contact",
                "Admin and maintenance notes",
            ],
            faqs=[
                {"question": "Can the bot answer from our own documents?", "answer": "Yes. With retrieval-based grounding, the assistant can be limited to approved source content such as service pages, FAQs or documentation."},
                {"question": "Can it collect leads?", "answer": "The conversation can guide interested visitors to an enquiry form or agreed handover path. It should not be treated as a replacement for a confirmed enquiry record."},
                {"question": "Will it always answer correctly?", "answer": "No AI system is perfect. We scope the assistant to a clear purpose, use approved sources and include a fallback path for questions it cannot handle reliably."},
            ],
            sort_order=4,
            featured=True,
        ),
        _service(
            category_id=ai,
            name="Custom AI Solutions",
            slug="custom-ai-solutions",
            icon="brain-circuit",
            tagline="Project-specific AI solutions shaped around real requirements.",
            short_description="We explore and develop AI-powered solutions based on the client's objectives, technical requirements, available integrations and implementation feasibility.",
            intro="Not every problem fits an off-the-shelf product. We start with the requirement, assess what is technically feasible and explore a project-specific combination of AI, automation, application development and integration.",
            what_is="A custom AI solution is designed for a specific objective instead of being assembled from a fixed product list. The first step is a feasibility review: what the process needs, what data and integrations are available and what should be built versus bought.",
            what_we_can_build=[
                "Project-specific AI-powered application features",
                "Custom intelligent workflows",
                "AI-assisted internal tools",
                "Knowledge and document processing assistants",
                "Integrated AI and automation combinations",
                "Feasibility reviews and prototypes for a defined use case",
            ],
            problems=[
                "A requirement that existing tools do not address cleanly",
                "A process that mixes AI, automation and custom application logic",
                "Uncertainty about whether an AI idea is technically practical",
                "Multiple disconnected steps that need one coordinated workflow",
                "A need to validate a concept before investing in a full build",
            ],
            capabilities=[
                "Requirement discovery and feasibility assessment",
                "Solution architecture for the agreed scope",
                "AI model and provider selection based on requirements",
                "Integration with existing applications and data sources",
                "Automation and application workflow development",
                "Testing, review and iterative improvement",
            ],
            deliverables=[
                "Requirement and feasibility summary",
                "Proposed solution architecture",
                "Agreed prototype or working implementation",
                "Integration and configuration within scope",
                "Test results and known limitations",
                "Handover and next-step guidance",
            ],
            faqs=[
                {"question": "Do you guarantee that every AI idea is feasible?", "answer": "No. Every engagement begins with an honest feasibility review. If a requirement is not practical within the available data, tools and budget, we will explain why and explore alternatives."},
                {"question": "Are these ready-made products?", "answer": "No. Custom solutions are built around the specific project requirements and available integrations, not taken from a fixed catalogue."},
                {"question": "Can we start small?", "answer": "Yes. A focused prototype or feasibility stage is often the safest way to validate value before expanding the scope."},
            ],
            sort_order=5,
            featured=True,
        ),
        _service(
            category_id=creative,
            name="Video Editing",
            slug="video-editing",
            icon="scissors",
            tagline="Clean, purposeful edits shaped around the content and its goal.",
            short_description="Video editing based on the project's content and promotional requirements.",
            intro="Good editing keeps attention on the message. We shape footage into a clear, well-paced video with consistent pacing, captions, sound balance and a finish suited to the platform where it will be published.",
            what_is="Video editing takes raw footage and turns it into a finished piece for a specific purpose. That can mean a concise promotional edit, a product walkthrough, a social cut or a longer content video.",
            what_we_can_build=[
                "Promotional video edits", "Social media video cuts", "Product walkthrough edits",
                "Explainer and service videos", "Event and highlight reels",
                "Short-form vertical edits",
            ],
            problems=[
                "Raw footage that needs a clear structure and pace",
                "Long recordings that need a focused, shareable cut",
                "Videos that need captions and consistent branding",
                "Content that must be adapted for multiple screen formats",
                "A promotional message that needs to land quickly",
            ],
            capabilities=[
                "Story structure and sequence editing",
                "Pacing, trims and transition refinement",
                "Captions, titles and lower thirds",
                "Colour and audio balancing",
                "Format adaptation for agreed platforms",
                "Export settings for web and social delivery",
            ],
            deliverables=[
                "Edited master video",
                "Agreed aspect ratio and platform exports",
                "Captions or on-screen text where included",
                "One round of review changes where agreed",
                "Project file handover on request",
                "Final delivery files in the agreed formats",
            ],
            faqs=[
                {"question": "What do you need to start an edit?", "answer": "The raw footage, brand assets, any required script or key messages, and a clear description of where the final video will be used."},
                {"question": "Can you edit from a rough idea?", "answer": "Yes, provided the footage and direction are sufficient. We can help shape the structure, but a clear objective and usable source material are essential."},
                {"question": "How many revisions are included?", "answer": "Revision rounds are agreed in the project scope before work begins so expectations are clear for both sides."},
            ],
            sort_order=0,
        ),
        _service(
            category_id=creative,
            name="3D Motion Graphics",
            slug="3d-motion-graphics",
            icon="box",
            tagline="Animated 3D visuals that explain products, processes and ideas.",
            short_description="3D motion graphics and visually engaging animated content for products, brands and explanatory stories.",
            intro="Some ideas are easier to understand when they move. We create 3D motion graphics that visualise a product, process or concept with deliberate pacing and clear visual hierarchy.",
            what_is="3D motion graphics combine modelled elements, materials, lighting, camera movement and animation to communicate an idea. The work is planned around a specific message rather than decoration for its own sake.",
            what_we_can_build=[
                "3D product visualisations", "Animated logo reveals", "Explainer motion graphics",
                "Abstract brand visuals", "Animated user-interface sequences",
                "Looping social media motion assets",
            ],
            problems=[
                "Explaining how a product works without filming every detail",
                "Launching a product with a distinctive visual centrepiece",
                "Making a complex process easier to understand",
                "Adding polished motion to a brand or campaign",
                "Creating visual content that stands out in a feed",
            ],
            capabilities=[
                "3D modelling and scene assembly for the agreed subject",
                "Materials, lighting and camera choreography",
                "Keyframe animation and motion timing",
                "Text and graphic integration",
                "Stylised or product-focused visual treatments",
                "Rendered output for agreed formats",
            ],
            deliverables=[
                "Storyboard or animatic for the agreed concept",
                "3D animated sequence in the agreed resolution",
                "Platform-specific exports where required",
                "Audio integration if supplied in scope",
                "Review round as agreed",
                "Final rendered video files",
            ],
            faqs=[
                {"question": "Do you create the 3D models too?", "answer": "Yes, modelling can be included in the scope. Complexity and available reference material determine the level of detail that is practical."},
                {"question": "How long does a 3D animation take?", "answer": "Timeline depends on the length, modelling detail, number of shots and review rounds. A clear scope is agreed before production starts."},
                {"question": "Can 3D motion graphics be combined with video footage?", "answer": "Yes. 3D elements can be integrated with live footage or edited alongside it as part of a larger promotional video."},
            ],
            sort_order=1,
        ),
        _service(
            category_id=creative,
            name="Advertisement Editing",
            slug="advertisement-editing",
            icon="megaphone",
            tagline="Promotional edits built for clarity, pace and platform.",
            short_description="Edited promotional content for products and brands, shaped for the agreed campaign or placement.",
            intro="An advertisement has a few seconds to earn attention. We edit promotional footage into a focused message with a clear hook, readable captions and a call to action suited to the placement.",
            what_is="Advertisement editing turns product or brand footage into a concise promotional video. The edit is shaped around the platform, audience and action the content should encourage.",
            what_we_can_build=[
                "Short product advertisement edits", "Social media ad cuts", "Brand awareness promos",
                "Seasonal or launch campaign edits", "Multiple aspect-ratio ad versions",
                "Caption-led performance creatives",
            ],
            problems=[
                "A promotion that needs to communicate value quickly",
                "One set of footage that must work across multiple placements",
                "Ad creative that feels inconsistent with the brand",
                "Videos that need stronger hooks and clearer calls to action",
                "A launch that needs several short, focused edits",
            ],
            capabilities=[
                "Hook-first short-form editing",
                "Caption and text-led storytelling",
                "Brand colour and typography application",
                "Aspect-ratio adaptation for agreed placements",
                "Pacing and sound design for short formats",
                "Export variants for campaign testing",
            ],
            deliverables=[
                "Edited advertisement video",
                "Agreed aspect-ratio variants",
                "On-screen captions and call to action",
                "Branded graphics where supplied in scope",
                "Review changes as agreed",
                "Final platform-ready exports",
            ],
            faqs=[
                {"question": "Do you manage paid ad campaigns?", "answer": "No. This service covers creative editing and production. Media buying, budget management and campaign performance guarantees are not part of this scope unless separately agreed."},
                {"question": "Can you work with footage we already have?", "answer": "Yes. We review the supplied footage and brand assets first and confirm whether they are sufficient for the intended edit."},
                {"question": "Can you make multiple versions for testing?", "answer": "Yes. Variant edits with different hooks, lengths or aspect ratios can be included in the agreed scope."},
            ],
            sort_order=2,
        ),
        _service(
            category_id=creative,
            name="Product Promotional Videos",
            slug="product-promotional-videos",
            icon="play-circle",
            tagline="Product stories that show what it does and why it matters.",
            short_description="Product-focused videos that communicate product features and key messages.",
            intro="A product video should make the value easy to see. We plan and produce promotional videos that present the product, highlight its key features and leave viewers with a clear understanding of what it offers.",
            what_is="Product promotional video production brings script, visuals, motion, editing and sound together around a product's key message. It can use supplied footage, screen recordings, 3D visuals or a combination depending on the product.",
            what_we_can_build=[
                "Product launch videos", "Feature highlight videos", "SaaS product demos",
                "E-commerce product promos", "App promo videos", "Investor or sales overview videos",
            ],
            problems=[
                "Launching a new product with a clear story",
                "Explaining features that are hard to describe in text",
                "Giving sales teams a consistent product overview",
                "Making a digital product feel tangible and easy to understand",
                "Reusing one master video across website and social channels",
            ],
            capabilities=[
                "Concept and script development for the product story",
                "Storyboard and visual direction",
                "Screen recording, footage or 3D visual integration",
                "Voice-over, music and sound coordination",
                "Editing, motion graphics and captions",
                "Master and platform-specific exports",
            ],
            deliverables=[
                "Approved script and visual direction",
                "Finished product promotional video",
                "Captioned versions for social viewing",
                "Aspect-ratio exports as agreed",
                "Thumbnail or cover frame",
                "Final delivery package",
            ],
            faqs=[
                {"question": "Can you produce a product video without filming?", "answer": "Yes. Depending on the product, screen recordings, supplied assets, motion graphics and 3D visuals can be combined without a live shoot."},
                {"question": "Who provides the voice-over?", "answer": "Voice-over can be sourced, supplied by you, or replaced with on-screen text depending on the agreed direction and budget."},
                {"question": "Can the same video be used on our website and social media?", "answer": "Yes. A master edit plus platform-specific cutdowns and aspect ratios can be included in the agreed scope."},
            ],
            sort_order=3,
            featured=True,
        ),
    ]

    for svc in services:
        db.execute(
            """
            INSERT INTO services (
                id, category_id, name, slug, tagline, short_description, intro, what_is,
                what_we_can_build, problems, capabilities, deliverables, faqs, icon, image_url,
                related_project_category_ids, is_featured, sort_order, is_published, is_archived,
                meta_title, meta_description, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?, ?, ?)
            """,
            (
                svc["id"], svc["category_id"], svc["name"], svc["slug"], svc["tagline"],
                svc["short_description"], svc["intro"], svc["what_is"], j(svc["what_we_can_build"]),
                j(svc["problems"]), j(svc["capabilities"]), j(svc["deliverables"]), j(svc["faqs"]),
                svc["icon"], svc["image_url"], j(svc["related_project_category_ids"]),
                svc["is_featured"], svc["sort_order"], svc["meta_title"], svc["meta_description"],
                svc["created_at"], svc["updated_at"],
            ),
        )

    svc_by_slug = {s["slug"]: s["id"] for s in services}

    # Suggested portfolio categories (content only — no fictional projects are seeded).
    project_categories = [
        ("Web Development", "web-development", "Business websites, landing pages, portfolios and content-driven web experiences."),
        ("Full-Stack Applications", "full-stack-applications", "Complete web applications with frontend, backend, databases and integrations."),
        ("AI & Automation", "ai-automation", "AI-powered features, connected workflows and automation pipelines."),
        ("AI Chatbots", "ai-chatbots", "Website and application assistants built on approved knowledge sources."),
        ("Creative Production", "creative-production", "Edited video, promotional content and creative production work."),
        ("3D Motion Graphics", "3d-motion-graphics", "Animated 3D visuals, product visualisations and motion graphics."),
        ("Advertisement Editing", "advertisement-editing", "Promotional ad edits shaped for short-form and campaign placements."),
        ("Product Promotional Videos", "product-promotional-videos", "Product-focused videos that communicate features and key messages."),
        ("Custom Projects", "custom-projects", "Experimental, personal and project-specific builds outside the usual categories."),
    ]
    project_cat_ids: dict[str, str] = {}
    for idx, (name, slug, desc) in enumerate(project_categories):
        cid = new_id()
        project_cat_ids[slug] = cid
        db.execute(
            """
            INSERT INTO project_categories
                (id, name, slug, description, image_url, sort_order, is_published, is_archived, created_at, updated_at)
            VALUES (?, ?, ?, ?, '', ?, 1, 0, ?, ?)
            """,
            (cid, name, slug, desc, idx, now, now),
        )

    # Map services to relevant project categories so related work appears on service pages.
    service_category_map = {
        "web-development": ["web-development"],
        "full-stack-web-development": ["full-stack-applications", "web-development"],
        "ai-automation": ["ai-automation"],
        "ai-integration": ["ai-automation", "full-stack-applications"],
        "ai-chatbot-development": ["ai-chatbots", "ai-automation"],
        "custom-ai-solutions": ["ai-automation", "custom-projects"],
        "video-editing": ["creative-production"],
        "3d-motion-graphics": ["3d-motion-graphics", "creative-production"],
        "advertisement-editing": ["advertisement-editing", "creative-production"],
        "product-promotional-videos": ["product-promotional-videos", "creative-production"],
    }
    for slug, cat_slugs in service_category_map.items():
        db.execute(
            "UPDATE services SET related_project_category_ids = ? WHERE id = ?",
            (j([project_cat_ids[s] for s in cat_slugs]), svc_by_slug[slug]),
        )

    packages = [
        {
            "title": "Business Digital Presence",
            "slug": "business-digital-presence",
            "short_description": "A professional business website with the relevant frontend, backend and enquiry flow to establish a clear digital presence.",
            "description": "A focused foundation for businesses that need to be found, understood and contacted online. The package can start with a business website and grow to include an optional AI chatbot where it serves visitors.",
            "services": [("web-development", 0), ("full-stack-web-development", 0), ("ai-chatbot-development", 1)],
            "order": 0,
        },
        {
            "title": "AI-Powered Business Experience",
            "slug": "ai-powered-business-experience",
            "short_description": "A website or application connected to AI integration, a chatbot and relevant workflow automation.",
            "description": "For businesses that want the product itself to be more intelligent. We combine a website or application with AI features, an optional relevant automation step and an assistant grounded in approved information.",
            "services": [("full-stack-web-development", 0), ("ai-integration", 0), ("ai-chatbot-development", 0), ("ai-automation", 1)],
            "order": 1,
        },
        {
            "title": "Business Automation Suite",
            "slug": "business-automation-suite",
            "short_description": "Connected AI automation, custom integrations and approved communication workflows.",
            "description": "Built for operational processes that involve repetitive steps across several tools. We map the workflow, connect approved systems and include relevant chatbot functionality where it improves communication.",
            "services": [("ai-automation", 0), ("ai-integration", 0), ("ai-chatbot-development", 1)],
            "order": 2,
        },
        {
            "title": "Product Promotion Pack",
            "slug": "product-promotion-pack",
            "short_description": "A coordinated creative pack for presenting a product through video, 3D motion graphics and promotional edits.",
            "description": "A product launch or campaign needs more than one asset. This combination brings product promotional video, 3D motion graphics, advertisement editing and video editing together around one product story.",
            "services": [("product-promotional-videos", 0), ("3d-motion-graphics", 0), ("advertisement-editing", 0), ("video-editing", 0)],
            "order": 3,
        },
        {
            "title": "Complete Digital Solution",
            "slug": "complete-digital-solution",
            "short_description": "Website development, AI integration, chatbot, relevant automation and promotional creative content in one coordinated engagement.",
            "description": "For requirements that cross several disciplines. We plan the wider solution together — from the website or application and its AI features to relevant automation and the promotional content that introduces it.",
            "services": [("web-development", 0), ("ai-integration", 0), ("ai-chatbot-development", 0), ("ai-automation", 1), ("product-promotional-videos", 0)],
            "order": 4,
        },
    ]
    for pkg in packages:
        pid = new_id()
        db.execute(
            """
            INSERT INTO combo_packages
                (id, title, slug, short_description, description, image_url, cta_label, cta_url,
                 sort_order, is_published, is_archived, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, '', 'REQUEST A CUSTOM SOLUTION', ?, ?, 1, 0, ?, ?)
            """,
            (
                pid, pkg["title"], pkg["slug"], pkg["short_description"], pkg["description"],
                f"/contact?package={pkg['slug']}", pkg["order"], now, now,
            ),
        )
        for idx, (svc_slug, optional) in enumerate(pkg["services"]):
            db.execute(
                "INSERT INTO package_services (package_id, service_id, is_optional, sort_order) VALUES (?, ?, ?, ?)",
                (pid, svc_by_slug[svc_slug], optional, idx),
            )


def _seed_admins(db, config) -> None:
    count = db.execute("SELECT COUNT(*) AS c FROM admin_users").fetchone()["c"]
    if count > 0:
        return
    emails = list(config.ADMIN_EMAILS)
    password = config.ADMIN_PASSWORD
    if not emails and config.SEED_DEFAULT_ADMINS:
        emails = list(config.DEFAULT_ADMIN_EMAILS)
        password = password or config.DEFAULT_ADMIN_PASSWORD
    if not emails or not password:
        return
    if len(password) < 10:
        # Refuse weak bootstrap credentials instead of silently weakening auth.
        return
    now = utcnow()
    for index, email in enumerate(emails, start=1):
        normalized = email.lower().strip()
        if not normalized or "@" not in normalized:
            continue
        db.execute(
            """
            INSERT OR IGNORE INTO admin_users
                (id, email, full_name, password_hash, role, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'admin', 1, ?, ?)
            """,
            (new_id(), normalized, f"Team Partner {index}", hash_password(password), now, now),
        )


def seed_database(db, config) -> None:
    _seed_content(db)
    _seed_admins(db, config)
    db.commit()
