import json
from datetime import date, timedelta
from sqlalchemy import select

from app.auth import hash_password
from app.database import session_scope
from app.models.campus import Club, ClubMembership, Event, PeerGroupMembership, PeerSupportGroup
from app.models.counselling import CounsellorAvailability
from app.models.system import AnonymousSurvey, NotificationPreference, PlatformSetting
from app.models.users import (
    ClubCoordinatorProfile,
    ConsentRecord,
    CounsellorProfile,
    StudentProfile,
    User,
)
from app.models.wellbeing import SupportResource


DEFAULT_RESOURCES = [
    {
        "title": "4-4-4-4 Box Breathing Exercise",
        "category": "self-help",
        "concern_tags": ["Stress", "Academic pressure", "General well-being"],
        "resource_type": "Exercise",
        "duration": "3 min",
        "description": "Use a steady four-count breathing rhythm to calm racing thoughts before classes or exams.",
        "steps": ["Inhale slowly for 4 seconds.", "Hold gently for 4 seconds.", "Exhale for 4 seconds.", "Pause for 4 seconds and repeat 4 cycles."],
    },
    {
        "title": "5-4-3-2-1 Sensory Grounding",
        "category": "self-help",
        "concern_tags": ["Stress", "Emotional difficulties"],
        "resource_type": "Practice",
        "duration": "5 min",
        "description": "Reconnect with your physical surroundings when overwhelm spikes.",
        "steps": ["Notice 5 things you see.", "Touch 4 textures.", "Listen for 3 sounds.", "Notice 2 scents.", "Identify 1 taste."],
    },
    {
        "title": "Sleep Hygiene & Wind-Down Checklist",
        "category": "self-help",
        "concern_tags": ["Sleep difficulties", "Stress"],
        "resource_type": "Wellness",
        "duration": "5 min",
        "description": "Build a predictable wind-down buffer before sleep to improve rest quality.",
        "steps": ["Dim bright screens 30 minutes before bed.", "Keep a consistent wake time.", "Write tomorrow's top 2 tasks down so your mind can let go.", "Do 3 minutes of slow breathing."],
    },
    {
        "title": "Study Planning & 25-Minute Focus Blocks",
        "category": "academic",
        "concern_tags": ["Academic pressure", "Stress"],
        "resource_type": "Workshop Guide",
        "duration": "15 min",
        "description": "Break large assignments and exam syllabi into small, realistic study blocks.",
        "steps": ["List all upcoming deadlines by urgency.", "Break the top task into 25-minute chunks.", "Take a 5-minute away-from-screen break after each block.", "Review progress at the end of the day."],
    },
    {
        "title": "Faculty & Peer Academic Mentoring",
        "category": "academic",
        "concern_tags": ["Academic pressure", "Financial concerns"],
        "resource_type": "Mentoring",
        "duration": "Booked session",
        "description": "Connect with department mentors for study strategies, subject guidance, and workload pacing.",
        "steps": ["Identify the course or topic causing friction.", "Book a mentoring slot via Campus Support.", "Bring 2 specific questions to your session."],
    },
    {
        "title": "Peer Listener & Wellness Circles",
        "category": "peer",
        "concern_tags": ["Loneliness", "Relationship concerns", "Emotional difficulties"],
        "resource_type": "Peer Group",
        "duration": "Weekly",
        "description": "Join moderated student circles to share campus experiences and feel less alone.",
        "steps": ["Browse Peer-Support Circles in Campus Connect.", "Review the community guidelines.", "Request to join a circle that matches your situation."],
    },
    {
        "title": "Campus Student Counselling Services",
        "category": "professional",
        "concern_tags": ["Emotional difficulties", "Stress", "Academic pressure", "Loneliness", "Relationship concerns"],
        "resource_type": "Counselling",
        "duration": "45 min session",
        "description": "Book a private one-on-one session (online or in-person) with a qualified college counsellor.",
        "steps": ["Review counsellor profiles and areas of support.", "Choose an available date and time slot.", "Optionally share what you would like to discuss."],
    },
    {
        "title": "Explore Campus Clubs & Interest Communities",
        "category": "campus",
        "concern_tags": ["Loneliness", "General well-being"],
        "resource_type": "Campus Life",
        "duration": "Ongoing",
        "description": "Build low-pressure social connections through clubs, workshops, sports, and volunteering.",
        "steps": ["Set your activity interests in Campus Connect.", "Explore recommended clubs and events.", "RSVP to one upcoming event this week."],
    },
    {
        "title": "Urgent & 24/7 Helpline Directory",
        "category": "emergency",
        "concern_tags": ["Emotional difficulties", "Crisis"],
        "resource_type": "Emergency Info",
        "duration": "24/7",
        "description": "MindBridge does not provide emergency intervention. If you feel unsafe or in immediate distress, contact national emergency or crisis helplines immediately.",
        "steps": ["India National Emergency: 112", "Tele-MANAS (24/7 Mental Health Helpline, India): 14416 or 1-800-891-4416", "International / US Lifeline: 988", "Notify a trusted friend, family member, or campus warden nearby."],
        "external_url": "https://telemanas.mohfw.gov.in/",
    },
]

DEFAULT_PEER_GROUPS = [
    {
        "name": "Academic Pressure Support Circle",
        "topic": "Academic pressure support",
        "description": "A supportive, moderated space to share strategies for handling coursework, deadlines, and exam weeks.",
        "guidelines": "Respect privacy, avoid giving medical advice, keep discussions supportive and non-judgmental.",
    },
    {
        "name": "First-Year Transition & Adjustment",
        "topic": "First-year adjustment",
        "description": "Navigating hostel life, new cities, new friendships, and college expectations together.",
        "guidelines": "Welcome newcomers warmly, respect boundaries, and report any disrespectful posts.",
    },
    {
        "name": "Study-Life Balance Crew",
        "topic": "Study-life balance",
        "description": "Practical habits for balancing academics, rest, hobbies, and personal time.",
        "guidelines": "Share constructive habits, celebrate small wins, and avoid toxic productivity comparisons.",
    },
    {
        "name": "Exam Prep & Focus Buddies",
        "topic": "Exam preparation",
        "description": "Structured encouragement and study-planning tips during midterms and finals.",
        "guidelines": "Stay encouraging, avoid sharing panic or unverified rumors about exams.",
    },
    {
        "name": "Campus Social Connection Circle",
        "topic": "Social connection",
        "description": "A welcoming circle for students looking to meet friendly peers and discover campus life.",
        "guidelines": "Be kind, inclusive, and respectful of everyone's pace.",
    },
]


def seed_defaults():
    with session_scope() as db:
        # 1. Platform Settings
        defaults = {
            "platform_name": ("MindBridge Campus Support", "Display name of the institutional portal"),
            "min_analytics_group_size": ("5", "Minimum group size required before showing disaggregated insights"),
            "allow_student_signup": ("true", "Allow public student self-registration"),
            "require_counsellor_approval": ("true", "Require admin approval for new counsellor accounts"),
            "require_club_approval": ("true", "Require admin approval for new clubs and coordinators"),
            "retention_days": ("365", "Data retention window in days"),
        }
        for key, (val, desc) in defaults.items():
            if db.get(PlatformSetting, key) is None:
                db.add(PlatformSetting(key=key, value=val, description=desc))

        # 2. Support Resources
        existing_titles = {r.title for r in db.scalars(select(SupportResource)).all()}
        for item in DEFAULT_RESOURCES:
            if item["title"] not in existing_titles:
                db.add(
                    SupportResource(
                        title=item["title"],
                        category=item["category"],
                        concern_tags_json=json.dumps(item["concern_tags"]),
                        resource_type=item["resource_type"],
                        duration=item["duration"],
                        description=item["description"],
                        steps_json=json.dumps(item["steps"]),
                        external_url=item.get("external_url", ""),
                    )
                )

        # 3. Demo Counsellor (Approved)
        counsellor_email = "dr.meera@mindbridge.edu"
        counsellor_user = db.scalar(select(User).where(User.email == counsellor_email))
        if counsellor_user is None:
            counsellor_user = User(
                name="Dr. Meera Nair",
                email=counsellor_email,
                password_hash=hash_password("Counsellor@123"),
                role="counsellor",
                status="active",
            )
            db.add(counsellor_user)
            db.flush()
            db.add(
                CounsellorProfile(
                    user_id=counsellor_user.id,
                    designation="Senior Student Counsellor",
                    department="Student Wellness Centre",
                    areas_of_support_json=json.dumps(["Academic pressure", "Stress", "Sleep difficulties", "Adjustment"]),
                    availability_summary="Mon–Fri, 9:30 AM – 4:30 PM",
                    contact_info="wellness@mindbridge.edu · Ext. 2401",
                    bio="Supports undergraduate and postgraduate students with academic overwhelm, transition stress, and healthy routines.",
                    is_approved=True,
                )
            )
            db.add(NotificationPreference(user_id=counsellor_user.id))
            for dow in range(0, 5):
                db.add(CounsellorAvailability(counsellor_id=counsellor_user.id, day_of_week=dow, start_time="09:30", end_time="12:30"))
                db.add(CounsellorAvailability(counsellor_id=counsellor_user.id, day_of_week=dow, start_time="14:00", end_time="16:30"))

        # Second approved counsellor for realistic choice
        counsellor2_email = "arjun.rao@mindbridge.edu"
        counsellor2_user = db.scalar(select(User).where(User.email == counsellor2_email))
        if counsellor2_user is None:
            counsellor2_user = User(
                name="Arjun Rao",
                email=counsellor2_email,
                password_hash=hash_password("Counsellor@123"),
                role="counsellor",
                status="active",
            )
            db.add(counsellor2_user)
            db.flush()
            db.add(
                CounsellorProfile(
                    user_id=counsellor2_user.id,
                    designation="Campus Well-being Advisor",
                    department="Student Support Services",
                    areas_of_support_json=json.dumps(["Loneliness", "Peer connection", "Career & study balance"]),
                    availability_summary="Mon–Fri, 10:00 AM – 5:00 PM",
                    contact_info="arjun.rao@mindbridge.edu · Ext. 2408",
                    bio="Focuses on first-year adaptation, peer relationships, and academic motivation.",
                    is_approved=True,
                )
            )
            db.add(NotificationPreference(user_id=counsellor2_user.id))
            for dow in range(0, 5):
                db.add(CounsellorAvailability(counsellor_id=counsellor2_user.id, day_of_week=dow, start_time="10:00", end_time="13:00"))
                db.add(CounsellorAvailability(counsellor_id=counsellor2_user.id, day_of_week=dow, start_time="14:30", end_time="17:00"))

        # 4. Demo Club Coordinator + Approved Clubs + Upcoming Events
        coord_email = "coordinator@mindbridge.edu"
        coord_user = db.scalar(select(User).where(User.email == coord_email))
        if coord_user is None:
            coord_user = User(
                name="Ananya Sharma",
                email=coord_email,
                password_hash=hash_password("Coordinator@123"),
                role="coordinator",
                status="active",
            )
            db.add(coord_user)
            db.flush()
            db.add(
                ClubCoordinatorProfile(
                    user_id=coord_user.id,
                    club_name="Mindful Campus Collective",
                    club_category="Wellness and peer support",
                    department="Student Affairs",
                    contact_info="clubs@mindbridge.edu",
                    is_approved=True,
                )
            )
            db.add(NotificationPreference(user_id=coord_user.id))

        today = date.today()
        demo_clubs = [
            {
                "name": "Mindful Campus Collective",
                "category": "Wellness and peer support",
                "department": "All Departments",
                "description": "Guided mindfulness walks, breathwork breaks, and low-pressure social evenings across campus.",
                "meeting_schedule": "Wednesdays, 5:00 PM",
                "contact_email": "wellnessclub@mindbridge.edu",
                "coordinator_id": coord_user.id,
                "status": "approved",
            },
            {
                "name": "CodeNest Technical Guild",
                "category": "Technical",
                "department": "Computer Science",
                "description": "Collaborative coding nights, peer study groups, and beginner-friendly build sprints.",
                "meeting_schedule": "Fridays, 5:30 PM",
                "contact_email": "codenest@mindbridge.edu",
                "coordinator_id": coord_user.id,
                "status": "approved",
            },
            {
                "name": "Canvas & Ink Literary & Art Society",
                "category": "Art and creativity",
                "department": "Humanities & Design",
                "description": "Creative writing circles, sketching meetups, book swaps, and open-mic storytelling.",
                "meeting_schedule": "Thursdays, 4:30 PM",
                "contact_email": "canvasink@mindbridge.edu",
                "coordinator_id": coord_user.id,
                "status": "approved",
            },
            {
                "name": "Campus Seva Volunteering Network",
                "category": "Social service",
                "department": "All Departments",
                "description": "Community outreach, tutoring drives, and campus sustainability initiatives.",
                "meeting_schedule": "Saturdays, 10:00 AM",
                "contact_email": "seva@mindbridge.edu",
                "coordinator_id": coord_user.id,
                "status": "approved",
            },
        ]
        club_map = {}
        for cdata in demo_clubs:
            club = db.scalar(select(Club).where(Club.name == cdata["name"]))
            if club is None:
                club = Club(**cdata)
                db.add(club)
                db.flush()
            club_map[cdata["name"]] = club

        existing_events = {e.title for e in db.scalars(select(Event)).all()}
        demo_events = [
            {
                "club_id": club_map["Mindful Campus Collective"].id,
                "title": "Evening Breathwork & Tea Social",
                "category": "Wellness and peer support",
                "description": "Unwind after classes with 15 minutes of guided breathing followed by warm tea and friendly conversation.",
                "event_date": (today + timedelta(days=3)).isoformat(),
                "event_time": "5:30 PM",
                "venue": "Student Courtyard Lawn",
                "capacity": 40,
                "registration_deadline": (today + timedelta(days=2)).isoformat(),
                "interest_tags_json": json.dumps(["Wellness", "Mindfulness", "Social connection"]),
                "target_departments_json": json.dumps(["All Departments"]),
            },
            {
                "club_id": club_map["CodeNest Technical Guild"].id,
                "title": "Peer Study & Prototype Jam",
                "category": "Technical",
                "description": "Bring a mini project or exam topic and work alongside peers with snacks and mentor support.",
                "event_date": (today + timedelta(days=5)).isoformat(),
                "event_time": "6:00 PM",
                "venue": "Innovation Lab, Block C",
                "capacity": 60,
                "registration_deadline": (today + timedelta(days=4)).isoformat(),
                "interest_tags_json": json.dumps(["Technical", "Coding", "Study groups"]),
                "target_departments_json": json.dumps(["Computer Science", "Engineering"]),
            },
            {
                "club_id": club_map["Canvas & Ink Literary & Art Society"].id,
                "title": "Sketch & Story Circle",
                "category": "Art and creativity",
                "description": "Zero-pressure creative evening — doodle, journal, or share a short poem with fellow students.",
                "event_date": (today + timedelta(days=7)).isoformat(),
                "event_time": "4:30 PM",
                "venue": "Design Studio 204",
                "capacity": 35,
                "registration_deadline": (today + timedelta(days=6)).isoformat(),
                "interest_tags_json": json.dumps(["Art", "Literature", "Creative writing"]),
                "target_departments_json": json.dumps(["All Departments"]),
            },
            {
                "club_id": club_map["Campus Seva Volunteering Network"].id,
                "title": "Campus Green Walk & Care Drive",
                "category": "Social service",
                "description": "Morning campus walk and community care kit packing with student volunteers.",
                "event_date": (today + timedelta(days=10)).isoformat(),
                "event_time": "9:30 AM",
                "venue": "Main Heritage Plaza",
                "capacity": 80,
                "registration_deadline": (today + timedelta(days=9)).isoformat(),
                "interest_tags_json": json.dumps(["Volunteering", "Social service", "Outdoors"]),
                "target_departments_json": json.dumps(["All Departments"]),
            },
        ]
        for edata in demo_events:
            if edata["title"] not in existing_events:
                db.add(Event(**edata))

        # 5. Peer Support Groups
        existing_groups = {g.name for g in db.scalars(select(PeerSupportGroup)).all()}
        for gdata in DEFAULT_PEER_GROUPS:
            if gdata["name"] not in existing_groups:
                db.add(PeerSupportGroup(**gdata, moderator_id=counsellor_user.id))

        # 6. Demo Student Account
        student_email = "student@mindbridge.edu"
        student_user = db.scalar(select(User).where(User.email == student_email))
        if student_user is None:
            student_user = User(
                name="Aarav Verma",
                email=student_email,
                password_hash=hash_password("Student@123"),
                role="student",
                status="active",
            )
            db.add(student_user)
            db.flush()
            db.add(
                StudentProfile(
                    user_id=student_user.id,
                    usn="1MB23CS042",
                    department="Computer Science",
                    year_of_study=3,
                    semester=5,
                    section="A",
                    assigned_counsellor_id=counsellor_user.id,
                )
            )
            db.add(NotificationPreference(user_id=student_user.id))
            for scope, granted in [
                ("share_checkins_with_counsellor", True),
                ("share_reflections_with_counsellor", False),
                ("followup_reminders", True),
                ("anonymous_research", True),
            ]:
                db.add(ConsentRecord(student_id=student_user.id, scope=scope, granted=granted))

        # 7. Default Active Anonymous Well-being Pulse Survey
        if db.scalar(select(AnonymousSurvey)) is None:
            db.add(
                AnonymousSurvey(
                    title="Campus Well-being Pulse (Semester Check)",
                    description="An optional, strictly anonymous pulse survey to help the college understand academic pressure and support availability. Responses are never linked to your profile.",
                    is_active=True,
                )
            )
