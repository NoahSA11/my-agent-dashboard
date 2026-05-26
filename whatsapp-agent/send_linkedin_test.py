import requests, sys
sys.stdout.reconfigure(encoding="utf-8")

message = """LinkedIn Agent — Monday, May 25

DRAFTS READY FOR REVIEW:

━━━━━━━━━━━━━━━━━━━━━━━
OPTION 1 — Observations & Takes / AI in MarOps
Visual: Side-by-side Canva card comparing Marketing Ops (2023) vs GTM Engineer (2026) job description keywords

A new job title is spreading across GTM teams: GTM Engineer.

No established career path. Companies are pulling from marketing ops, sales ops, data engineering, and product wherever they can find someone who can actually build.

The job description is basically: make AI work inside a real go-to-market motion. Not evaluate it. Ship it.

Here's the thing.

Most ops practitioners already have this muscle. Connecting systems, writing workflow logic, building the automation layer between tools — we've been doing that for years. GTM Engineering has a newer name. The work is familiar.

What's actually shifted is the expectation that you build with AI in the stack, not just around it. The scope expanded. The fundamentals didn't.

I find that part genuinely interesting. And a little validating, honestly.

If you're in ops right now and wondering where AI leaves you — I think you're closer to the center than the edge.

What's your read? Is GTM Engineering a real new discipline, or just a rebrand of what solid ops people already do? 👇

━━━━━━━━━━━━━━━━━━━━━━━
OPTION 2 — MarOps / HubSpot
Visual: Screenshot of Google Drive app inside a HubSpot contact record with Breeze document summary card

HubSpot's Google Drive integration just hit public beta.

Connect personal drives, shared drives, folders, and files to any object type. Run file management through workflows. Get Breeze-powered document summaries right from the record middle panel.

On the surface it looks like a file sync. In practice it closes a gap that's been annoying ops teams for a while.

The amount of context that lives outside CRM — proposals in Drive, onboarding docs in shared folders, contracts buried in email threads — is enormous. Getting that into HubSpot automatically is the kind of update that won't win a product launch demo, but changes daily workflows in ways that actually matter.

There's a broader pattern here too. Every release cycle, HubSpot adds one more thing that used to require a third-party tool. Meetings index. Duplicate detection scoring. AI image generation. Now document management.

The platform is getting harder to leave. Whether that's a good thing depends entirely on your stack.

Any ops folks already in the beta? Curious what the edge cases look like in practice. 👇

━━━━━━━━━━━━━━━━━━━━━━━
OPTION 3 — Job Search: Honest Journey
Visual: None needed — personal voice post

The headline keeps appearing: AI is replacing marketing ops teams.

I'm 5 weeks into a job search. Here's what I'm actually seeing.

Roles exist. They're active. Teams are hiring for HubSpot, RevOps, and marketing automation right now.

What's different is what they're asking for. Every job description includes some version of "experience with AI tools" or "ability to build and manage automations." The bar for what solid looks like has moved. And moved fast.

I've been building throughout this search. HubSpot dev portal with real ops scenarios. Claude skills connected to live data. Automations I would have needed a developer for 18 months ago.

Partly because it keeps me sharp. Mostly because these are the actual tools the job requires now.

The honest version of what's happening: the role is expanding. The expectation is higher. Practitioners who can build with AI are more valuable. Those who can't are more exposed.

5 weeks in. Still looking. Still building.

Are you seeing the same shift in job descriptions right now? 👇

━━━━━━━━━━━━━━━━━━━━━━━
Reply in Co Work to approve one. Full drafts also in linkedin-drafts.md
— LinkedIn Agent"""

resp = requests.post("http://localhost:8080/api/send", json={
    "recipient": "972584967144",
    "message": message
}, timeout=10)
print(resp.json())
