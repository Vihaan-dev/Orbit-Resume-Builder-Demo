"""Anonymous browser ownership and request limits for the Orbit demo."""

from ipaddress import ip_address
from hashlib import sha256
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.db import transaction
from django.http import JsonResponse
from django.middleware.csrf import CsrfViewMiddleware

SAFE = {"GET", "HEAD", "OPTIONS"}


def _allowed(bucket, limit):
    cache = caches["demo_quota"]
    if cache.add(bucket, 1, timeout=3600):
        return True
    try:
        return cache.incr(bucket) <= limit
    except ValueError:
        return False


def _ip_key(request):
    # Render's public Cloudflare ingress supplies CF-Connecting-IP.
    # Never accept forwarded headers on a direct/local connection.
    value = (request.META.get("HTTP_CF_CONNECTING_IP") if settings.ORBIT_RENDER_INGRESS
             else request.META.get("REMOTE_ADDR"))
    try:
        address = str(ip_address(value or ""))
    except ValueError:
        return None
    return sha256(address.encode()).hexdigest()


def _limited():
    response = JsonResponse({"message": "Rate limit reached. Try again later."}, status=429)
    response["Retry-After"] = "3600"
    return response


def seed_demo_resume(user):
    """Create the editable, fictional starter for a guest."""
    from types import SimpleNamespace
    from resumes.models import Resume
    from resumes.serializers import ResumeCreateSerializer

    existing = Resume.objects.filter(owner=user).order_by("created_at").first()
    if existing:
        upgrade_untouched_starter(existing)
        return existing
    serializer = ResumeCreateSerializer(data={
        "title": "Vihaan Mehrotra — Resume",
        "template_key": "external-standard",
        "visual_theme_key": "external-standard",
        "pages": 1,
    }, context={"request": SimpleNamespace(user=user)})
    serializer.is_valid(raise_exception=True)
    resume = serializer.save()
    populate_demo_sections(resume)
    return resume


def _upgrade_untouched_starter(resume):
    """Upgrade the original starter only when its content is unchanged."""
    expected = {
        "header": {"name": "Alex Morgan", "roll_no": "", "department": "",
                   "degree": "", "institution": "", "gender": "",
                   "email": "alex@example.com", "phone": ""},
        "education": [{"examination": "B.Tech", "university": "Example University",
                       "institute": "Example University", "year": "", "cpi": ""}],
        "key_projects": [{"title": "Campus Library Dashboard", "organization": "",
                          "summary": "", "timeline": "",
                          "bullets": ["Built a dashboard to track fictional library inventory."]}],
        "technical_skills": [{"category": "Languages", "skills": ["Python"]}],
    }
    if resume.title != "Alex Morgan — Resume":
        return
    # Update only exact earlier starter values, preserving user edits.
    header = resume.sections.filter(section_type__key="header").first()
    if header:
        entry = header.entries.filter(order=0).first()
        old_header = {"name": "Alex Morgan", "roll_no": "DEMO2026", "department": "Computer Science",
                      "degree": "B.Tech", "institution": "Example University", "gender": "",
                      "email": "alex@example.com", "phone": "+1 202 555 0142"}
        if entry and entry.content == old_header and not entry.raw_input:
            entry.content = {**old_header, "gender": "Female"}
            entry.save(update_fields=["content"])
            resume.latex_cache_valid = False
            resume.save(update_fields=["latex_cache_valid"])
    education = resume.sections.filter(section_type__key="education").first()
    if education:
        entry = education.entries.filter(order=0).first()
        old_education = [{"examination": "B.Tech in Computer Science", "university": "Example University",
                          "institute": "Example University", "year": "2022–2026", "cpi": "8.4/10"}]
        if entry and entry.content == [{**old_education[0], "examination": "B.Tech Computer Science"}] and not entry.raw_input:
            entry.content = [{**old_education[0], "examination": "B.tech CSE"}]
            entry.save(update_fields=["content"])
            resume.latex_cache_valid = False
            resume.save(update_fields=["latex_cache_valid"])
        if entry and entry.content == old_education and not entry.raw_input:
            entry.content = [{**old_education[0], "examination": "B.tech CSE"}]
            entry.save(update_fields=["content"])
            resume.latex_cache_valid = False
            resume.save(update_fields=["latex_cache_valid"])
    found = {}
    for entry in resume.sections.prefetch_related("entries").all():
        key = entry.section_type.key
        for item in entry.entries.all():
            if item.raw_input or (item.content and (key in found or item.content != expected.get(key))):
                return
            if item.content:
                found[key] = item.content
    if found != expected:
        return
    with transaction.atomic():
        populate_demo_sections(resume)
        resume.latex_cache_valid = False
        resume.save(update_fields=["latex_cache_valid"])


def upgrade_untouched_starter(resume):
    _upgrade_untouched_starter(resume)
    if resume.title not in {"Alex Morgan — Resume", "Vihaan Mehrotra — Resume"}:
        return
    changed = False
    header = resume.sections.filter(section_type__key="header").first()
    if header:
        entry = header.entries.filter(order=0).first()
        if entry and isinstance(entry.content, dict) and not entry.raw_input:
            content = dict(entry.content)
            for key, old, new in [
                ("name", "Alex Morgan", "Vihaan Mehrotra"),
                ("gender", "Female", "Male"),
                ("institution", "Example University", "IIT Bombay"),
                ("department", "Computer Science", "CSE"),
            ]:
                if content.get(key) == old:
                    content[key] = new
            if content.get("email") == "alex@example.com":
                content["email"] = ""
            if content.get("phone") == "+1 202 555 0142":
                content["phone"] = ""
            if content.get("name") == "Vihaan Mehrotra":
                if content.get("department") == "CSE":
                    content["department"] = "Chemical Engineering"
                if not content.get("email"):
                    content["email"] = "vihaan.mehrotra.6@gmail.com"
                if not content.get("phone"):
                    content["phone"] = "+91 9741551524"
            if content != entry.content:
                entry.content = content
                entry.save(update_fields=["content"])
                changed = True
    education = resume.sections.filter(section_type__key="education").first()
    if education:
        for entry in education.entries.all():
            if not isinstance(entry.content, list) or entry.raw_input:
                continue
            content = []
            for row in entry.content:
                if isinstance(row, dict) and row.get("examination") == "B.tech CSE":
                    row = {**row, "examination": "B.tech Chemical Engineering"}
                    changed = True
                if isinstance(row, dict) and row.get("year") in {"2022–2026", "2022-2026"}:
                    row = {**row, "year": "2024–2028"}
                    changed = True
                if isinstance(row, dict) and row.get("university") == "Example University" and row.get("institute") == "Example University":
                    content.append({**row, "university": "IIT Bombay", "institute": "IIT Bombay",
                                    "cpi": "9.3/10" if row.get("cpi") == "8.4/10" else row.get("cpi", "")})
                else:
                    content.append(row)
            if content != entry.content:
                entry.content = content
                entry.save(update_fields=["content"])
                changed = True
    if resume.title == "Alex Morgan — Resume":
        resume.title = "Vihaan Mehrotra — Resume"
        changed = True
    fill_missing_demo_prompts(resume)
    if changed:
        resume.latex_cache_valid = False
        resume.save(update_fields=["title", "latex_cache_valid"])


def fill_missing_demo_prompts(resume):
    """Recover editable notes from saved project and responsibility content."""
    for section in resume.sections.filter(section_type__key__in=[
        "key_projects", "positions_of_responsibility", "professional_experience",
    ]):
        for entry in section.entries.filter(raw_input=""):
            content = entry.content
            if isinstance(content, list) and content and isinstance(content[0], dict):
                item = content[0]
                lines = [item.get("title") or item.get("role"), item.get("organization"),
                         item.get("timeline") or item.get("duration"), item.get("summary")]
                bullets = item.get("bullets", [])
                if isinstance(bullets, list):
                    lines.extend(bullets)
                text = "\n".join(line for line in lines if isinstance(line, str) and line.strip())
                if text:
                    entry.raw_input = text
                    entry.save(update_fields=["raw_input"])


def populate_demo_sections(resume):
    from resumes.models import SectionEntry

    examples = {
        "header": [{"name": "Vihaan Mehrotra", "roll_no": "DEMO2026", "department": "Chemical Engineering",
                    "degree": "B.Tech", "institution": "IIT Bombay", "gender": "Male",
                    "email": "vihaan.mehrotra.6@gmail.com", "phone": "+91 9741551524"}],
        "education": [[{"examination": "B.tech Chemical Engineering", "university": "IIT Bombay",
                        "institute": "IIT Bombay", "year": "2024–2028", "cpi": "9.3/10"}]],
        "key_projects": [
            [{"title": "Campus Library Dashboard", "organization": "Campus Library",
              "summary": "A web dashboard for tracking library inventory.",
              "timeline": "Jan 2025 – Apr 2025",
              "bullets": ["Built a searchable React and Django inventory interface with filters for book titles, shelves, and availability.",
                          "Added weekly borrowing reports and CSV export so library staff could review inventory trends and activity."]}],
            [{"title": "Study Planner", "organization": "Course Project",
              "summary": "A scheduling tool for study groups.", "timeline": "Aug 2024 – Nov 2024",
              "bullets": ["Implemented a Python calendar with task reminders and conflict checks for coordinating study group sessions."]}],
        ],
        "positions_of_responsibility": [
            [{"role": "Student Tech Club Coordinator", "organization": "Campus Tech Club",
              "duration": "2024–2025", "summary": "Coordinated student technology workshops.",
              "bullets": ["Organized weekly sessions and coordinated volunteer schedules."]}],
            [{"role": "Project Team Lead", "organization": "Software Lab",
              "duration": "2024", "summary": "Led a small student project team.",
              "bullets": ["Planned milestones and reviewed team contributions."]}],
        ],
        "technical_skills": [[{"category": "Languages", "skills": ["Python", "JavaScript", "SQL"]}]],
    }
    for section in resume.sections.select_related("section_type"):
        contents = examples.get(section.section_type.key, [])
        for order, content in enumerate(contents):
            SectionEntry.objects.update_or_create(
                section=section, order=order,
                defaults={"content": content, "content_origin": "manual",
                          "generation_status": "done"},
            )
    fill_missing_demo_prompts(resume)



@transaction.atomic
def ensure_guest(request):
    users = get_user_model().objects
    user = users.filter(pk=request.session.get("orbit_guest"), username__startswith="guest-").first()
    if user is None:
        ip = _ip_key(request)
        if not ip or not _allowed(f"ip-create-{ip}", 10) or not _allowed("guest-creation", 120):
            return None
        user = users.create_user(username=f"guest-{uuid4().hex}")
        seed_demo_resume(user)
        request.session.cycle_key()
        request.session["orbit_guest"] = user.pk
    return user


def guest_required(view, request, args, kwargs):
    raw = request._request
    ip = _ip_key(raw)
    if not ip or not _allowed(f"ip-api-{ip}", 600):
        return _limited()
    if raw.method not in SAFE:
        csrf = CsrfViewMiddleware(lambda req: None)
        if csrf.process_view(raw, lambda req: None, (), {}):
            return JsonResponse({"message": "Refresh the page and try again."}, status=403)
    user = ensure_guest(raw)
    if user is None:
        return JsonResponse({"message": "The demo is busy. Try again later."}, status=429)
    if raw.method not in SAFE:
        if not _allowed(f"ip-write-{ip}", 240) or not _allowed(f"guest-write-{user.pk}", 180) or not _allowed("global-write", 1000):
            return _limited()
        if raw.path.endswith(("/render/", "/style/", "/template/", "/refit/apply/")):
            if not _allowed("global-render", 250):
                return _limited()
        if raw.path.endswith(("/generate/", "/refit/preview/")):
            if not _allowed(f"ip-ai-{ip}", 12) or not _allowed(f"guest-ai-{user.pk}", 8) or not _allowed("global-ai", 40):
                return _limited()
    request.user = user
    return view(*args, **kwargs)


def synthetic_context(section):
    examples = {
        "key_projects": "Built an inventory dashboard for a fictional campus seed library.",
        "professional_experience": "Automated weekly inventory reports for a fictional museum.",
        "positions_of_responsibility": "Coordinated volunteer handoffs for a fictional repair café.",
        "courses": "Documented evaluation methods in a fictional data science course.",
    }
    if section in examples:
        return [{"entry_title": "Fictional example", "chunk": examples[section]}]
    return None
