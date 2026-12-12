from datetime import timedelta, date
from decimal import Decimal
import uuid

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from accounts.models import Profile, Skill, EmailVerificationToken
from teams.models import Team, TeamMembership, TeamInvitation
from learning.models import Activity, Material, Enrolment, Attendance, DiscussionThread, DiscussionReply
from assessments.models import Assessment, Question, AnswerOption, AssessmentAttempt, SubmittedAnswer
from projects.models import Project, ProjectMilestone, ProjectTask
from evidence.models import Evidence, EvidenceReview
from recognition.models import Achievement, UserAchievement, PointTransaction, Certificate, Reward
from notifications.models import Notification
from audit.models import AuditLog
from sync.models import SyncOperation

User = get_user_model()

DEMO_PASSWORD = "DemoYCP#2026!"
COUNTRIES = ["Uganda", "Kenya", "Tanzania", "Rwanda", "South Sudan"]
SKILLS = [
    "Digital literacy", "Python programming", "Web development", "Cybersecurity",
    "Data analysis", "Project management", "Graphic design", "Entrepreneurship",
    "Communication", "Leadership", "Networking", "Database management",
    "Digital marketing", "Research", "Problem solving",
]


def ensure(model, lookup, defaults=None):
    obj, created = model.objects.get_or_create(**lookup, defaults=defaults or {})
    return obj, created


class Command(BaseCommand):
    help = "Create an idempotent set of fictional YCP demonstration records."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=15, help="Target demo records per model (default: 15).")

    @transaction.atomic
    def handle(self, *args, **options):
        count = options["count"]
        if count < 1 or count > 15:
            self.stderr.write(self.style.ERROR("--count must be between 1 and 15."))
            return

        now = timezone.now()
        self.stdout.write(self.style.NOTICE(f"Preparing up to {count} demo records per model..."))

        # 1. Users, profiles, skills and verification tokens.
        participants = []
        for i in range(1, count + 1):
            email = f"demo.participant.{i:02d}@example.test"
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "full_name": f"YCP Demo Participant {i:02d}",
                    "role": "participant",
                    "country": COUNTRIES[(i - 1) % len(COUNTRIES)],
                    "email_verified": True,
                    "is_active": True,
                },
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save(update_fields=["password"])
            participants.append(user)
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.biography = profile.biography or f"Fictional demonstration profile {i:02d} for testing YCP features."
            profile.discipline = profile.discipline or ["Information Technology", "Business", "Agriculture", "Education", "Engineering"][(i - 1) % 5]
            profile.languages = profile.languages or "English, Luganda"
            profile.digital_literacy_level = profile.digital_literacy_level or ["beginner", "intermediate", "advanced"][(i - 1) % 3]
            profile.availability = profile.availability or "Weekdays and weekends"
            profile.interests = profile.interests or "Digital skills, innovation and community development"
            profile.education = profile.education or "Demonstration education record"
            profile.location = profile.location or ["Kampala", "Mukono", "Wakiso", "Jinja", "Mbarara"][(i - 1) % 5]
            profile.save()
            EmailVerificationToken.objects.get_or_create(user=user, used_at__isnull=True)

        service_users = {}
        for role, email, full_name in [
            ("facilitator", "demo.facilitator@example.test", "YCP Demo Facilitator"),
            ("admin", "demo.admin@example.test", "YCP Demo Administrator"),
            ("mentor", "demo.mentor@example.test", "YCP Demo Mentor"),
        ]:
            user, created = User.objects.get_or_create(
                email=email,
                defaults={"full_name": full_name, "role": role, "country": "Uganda", "email_verified": True, "is_active": True,
                          "is_staff": role == "admin", "is_superuser": role == "admin"},
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save(update_fields=["password"])
            service_users[role] = user
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.biography = profile.biography or f"Fictional YCP {role} demonstration account."
            profile.location = profile.location or "Kampala"
            profile.languages = profile.languages or "English, Luganda"
            profile.save()

        skill_objects = []
        for name in SKILLS[:count]:
            skill, _ = Skill.objects.get_or_create(name=name)
            skill_objects.append(skill)
        for i, user in enumerate(participants):
            profile = Profile.objects.get(user=user)
            profile.skills.add(skill_objects[i % len(skill_objects)])

        # 2. Teams, memberships and invitations.
        teams = []
        for i in range(1, count + 1):
            team, _ = ensure(Team, {"name": f"DEMO YCP Team {i:02d}"}, {
                "description": f"Fictional team {i:02d} for demonstrating collaboration and team management.",
                "objectives": "Build practical digital solutions for community challenges.",
                "country": COUNTRIES[(i - 1) % len(COUNTRIES)],
                "category": ["Technology", "Agriculture", "Education", "Health", "Enterprise"][(i - 1) % 5],
                "created_by": service_users["admin"], "max_members": 10, "status": "active",
            })
            teams.append(team)
            TeamMembership.objects.get_or_create(team=team, user=participants[i - 1], defaults={"role": "leader", "status": "active"})
            invitee = participants[i % len(participants)]
            TeamInvitation.objects.get_or_create(team=team, invitee=invitee, status="pending", defaults={
                "invited_by": participants[i - 1], "message": "Join this fictional YCP demonstration team.", "expires_at": now + timedelta(days=7)
            })

        # 3. Learning activities, materials, enrolments, attendance and discussions.
        activities = []
        for i in range(1, count + 1):
            activity, _ = ensure(Activity, {"slug": f"demo-ycp-learning-{i:02d}"}, {
                "title": f"DEMO YCP Learning Activity {i:02d}",
                "category": ["Digital Skills", "Programming", "Cybersecurity", "Entrepreneurship", "Data Literacy"][(i - 1) % 5],
                "level": ["beginner", "intermediate", "advanced"][(i - 1) % 3],
                "description": "Fictional learning activity for testing the YCP learning module.",
                "learning_outcomes": "Participants will practise the topic and demonstrate applied skills.",
                "country": COUNTRIES[(i - 1) % len(COUNTRIES)], "language": "English",
                "modality": ["online", "in_person", "hybrid"][(i - 1) % 3],
                "location": "Kampala, Uganda", "start_date": now - timedelta(days=10),
                "end_date": now + timedelta(days=45), "withdrawal_deadline": now + timedelta(days=5),
                "capacity": 40, "facilitator": service_users["facilitator"], "status": "published",
            })
            activities.append(activity)
            Material.objects.get_or_create(activity=activity, title=f"DEMO YCP Material {i:02d}", defaults={
                "material_type": "text", "description": "Sample learning material.",
                "content": "This is fictional sample learning content for demonstration and testing.",
                "downloadable": False, "low_bandwidth": True, "order": 1,
            })
            participant = participants[i - 1]
            enrolment, _ = Enrolment.objects.get_or_create(participant=participant, activity=activity, defaults={"status": ["active", "completed", "withdrawn"][(i - 1) % 3]})
            Attendance.objects.get_or_create(enrolment=enrolment, date=(now - timedelta(days=2)).date(), defaults={
                "status": ["present", "absent", "excused"][(i - 1) % 3], "notes": "Fictional attendance record.", "marked_by": service_users["facilitator"]
            })
            thread, _ = DiscussionThread.objects.get_or_create(activity=activity, author=participant, title=f"DEMO YCP Discussion {i:02d}", defaults={"body": "What practical lessons can we apply from this activity?"})
            DiscussionReply.objects.get_or_create(thread=thread, author=service_users["facilitator"], body=f"DEMO YCP facilitator response {i:02d}: Thank you for contributing.")

        # 4. Assessments, questions, options, attempts and submitted answers.
        assessments = []
        for i, activity in enumerate(activities, start=1):
            assessment, _ = ensure(Assessment, {"title": f"DEMO YCP Assessment {i:02d}"}, {
                "activity": activity, "description": "Fictional assessment for system demonstration.",
                "instructions": "Select the best answer. This is demonstration content.", "status": "published",
                "pass_mark": 50, "time_limit_minutes": 30, "max_attempts": 2,
                "available_from": now - timedelta(days=1), "available_until": now + timedelta(days=90),
                "show_results_immediately": True, "created_by": service_users["facilitator"],
            })
            assessments.append(assessment)
            question, _ = Question.objects.get_or_create(assessment=assessment, order=1, defaults={
                "text": f"DEMO question {i:02d}: Which practice best supports secure digital work?",
                "question_type": "mcq", "marks": 5, "explanation": "Use appropriate security controls and good digital practices."
            })
            options = []
            for j, text_value in enumerate(["Use strong authentication", "Share passwords", "Ignore updates", "Disable security controls"], start=1):
                option, _ = AnswerOption.objects.get_or_create(question=question, order=j, defaults={"text": text_value, "is_correct": j == 1})
                options.append(option)
            participant = participants[i - 1]
            attempt, _ = AssessmentAttempt.objects.get_or_create(assessment=assessment, participant=participant, attempt_number=1, defaults={
                "status": "graded", "submitted_at": now - timedelta(hours=2), "score": Decimal("5.00"),
                "total_marks": 5, "percentage": Decimal("100.00"), "passed": True,
                "feedback": "Fictional sample attempt; review the explanation for learning."
            })
            SubmittedAnswer.objects.get_or_create(attempt=attempt, question=question, defaults={
                "selected_option": options[0], "text_answer": "Use strong authentication.", "awarded_marks": Decimal("5.00"),
                "marker_feedback": "Correct sample response.", "graded_at": now - timedelta(hours=1)
            })

        # 5. Projects, milestones and tasks.
        projects = []
        milestones = []
        tasks = []
        for i, team in enumerate(teams, start=1):
            manager = participants[i - 1]
            project, _ = ensure(Project, {"title": f"DEMO YCP Community Project {i:02d}"}, {
                "team": team, "description": "Fictional project for demonstrating project planning and delivery.",
                "objectives": "Plan, implement, document and evaluate a community digital solution.",
                "project_manager": manager, "start_date": (now - timedelta(days=15)).date(),
                "end_date": (now + timedelta(days=90)).date(), "status": "active", "progress": 0,
                "created_by": service_users["admin"],
            })
            projects.append(project)
            milestone, _ = ProjectMilestone.objects.get_or_create(project=project, title=f"DEMO YCP Milestone {i:02d}", defaults={
                "description": "Complete the project planning and initial delivery activities.",
                "due_date": (now + timedelta(days=30)).date(), "status": "in_progress"
            })
            milestones.append(milestone)
            task, _ = ProjectTask.objects.get_or_create(project=project, title=f"DEMO YCP Task {i:02d}", defaults={
                "milestone": milestone, "description": "Complete and document this demonstration task.",
                "assigned_to": manager, "due_date": (now + timedelta(days=14)).date(),
                "status": ["todo", "in_progress", "review", "completed"][(i - 1) % 4],
                "priority": ["low", "medium", "high", "urgent"][(i - 1) % 4], "created_by": service_users["admin"]
            })
            tasks.append(task)

        # 6. Evidence files and reviews. These are plainly labelled text fixtures, not real evidence.
        for i in range(1, count + 1):
            project = projects[i - 1]
            task = tasks[i - 1]
            participant = participants[i - 1]
            evidence, created = Evidence.objects.get_or_create(project=project, title=f"DEMO YCP Evidence {i:02d}", defaults={
                "milestone": milestones[i - 1], "task": task, "submitted_by": participant,
                "description": "Fictional text attachment created only for software demonstration.",
                "evidence_type": "document", "status": ["pending", "under_review", "approved", "changes_requested"][(i - 1) % 4],
            })
            if created:
                evidence.file.save(f"demo_ycp_evidence_{i:02d}.txt", ContentFile(
                    (f"YCP DEMONSTRATION EVIDENCE {i:02d}\n\nThis is fictional test content. It is not an authentic project deliverable.\n").encode("utf-8")
                ), save=True)
            EvidenceReview.objects.get_or_create(evidence=evidence, reviewer=service_users["facilitator"], defaults={
                "decision": ["approved", "rejected", "changes_requested"][(i - 1) % 3],
                "comments": "Fictional review comment for demonstrating the evidence workflow."
            })

        # 7. Recognition, points, certificates and rewards.
        achievements = []
        categories = ["learning", "teamwork", "leadership", "project", "innovation", "general"]
        for i in range(1, count + 1):
            achievement, _ = Achievement.objects.get_or_create(name=f"DEMO YCP Achievement {i:02d}", defaults={
                "description": "Fictional achievement for demonstrating recognition features.",
                "category": categories[(i - 1) % len(categories)], "icon": "bi bi-trophy", "points": 10 * i, "is_active": True
            })
            achievements.append(achievement)
            participant = participants[i - 1]
            UserAchievement.objects.get_or_create(user=participant, achievement=achievement, defaults={
                "awarded_by": service_users["facilitator"], "reason": "Awarded as fictional demonstration data."
            })
            PointTransaction.objects.get_or_create(user=participant, transaction_type="earned", reference=f"demo-ycp-points-{i:02d}", defaults={
                "points": 10 * i, "reason": "Fictional demonstration points award.", "awarded_by": service_users["facilitator"]
            })
            Certificate.objects.get_or_create(certificate_number=f"DEMO-YCP-CERT-{i:04d}", defaults={
                "user": participant, "title": f"YCP Demonstration Certificate {i:02d}",
                "description": "Fictional certificate for software testing. Not an official qualification.",
                "issued_by": service_users["admin"], "status": "issued"
            })
            Reward.objects.get_or_create(name=f"DEMO YCP Reward {i:02d}", defaults={
                "description": "Fictional reward for demonstrating the rewards catalogue.", "points_required": 50 * i, "is_active": True
            })

        # 8. Notifications, audit logs and synchronisation queue entries.
        for i in range(1, count + 1):
            participant = participants[i - 1]
            Notification.objects.get_or_create(recipient=participant, title=f"DEMO YCP Notification {i:02d}", defaults={
                "actor": service_users["facilitator"], "category": "general",
                "message": "This is a fictional notification created for testing the YCP notification centre.",
                "link_url": "/notifications/", "is_read": i % 2 == 0,
                "read_at": now if i % 2 == 0 else None,
            })
            AuditLog.objects.get_or_create(actor=participant, action="demo.sample_created", object_type="YCPDemoRecord", object_id=f"{i:02d}", defaults={
                "description": "Fictional audit entry created by the YCP sample-data command.",
                "ip_address": "127.0.0.1", "user_agent": "YCP demo data seeder", "metadata": {"demo": True, "sequence": i}
            })
            SyncOperation.objects.get_or_create(user=participant, operation_id=uuid.uuid5(uuid.NAMESPACE_URL, f"ycp-demo-sync-{i}"), defaults={
                "operation_type": "demo.sample_operation", "payload": {"demo": True, "sequence": i},
                "status": ["pending", "synced", "failed"][(i - 1) % 3],
                "error_message": "Fictional sample failure; no real operation was executed." if i % 3 == 0 else ""
            })

        summary = [
            ("Users", User.objects.filter(email__startswith="demo.", email__endswith="@example.test").count()),
            ("Profiles", Profile.objects.filter(user__email__startswith="demo.", user__email__endswith="@example.test").count()),
            ("Skills", Skill.objects.filter(name__in=SKILLS[:count]).count()),
            ("Teams", Team.objects.filter(name__startswith="DEMO YCP Team ").count()),
            ("Team memberships", TeamMembership.objects.filter(team__name__startswith="DEMO YCP Team ").count()),
            ("Team invitations", TeamInvitation.objects.filter(team__name__startswith="DEMO YCP Team ").count()),
            ("Learning activities", Activity.objects.filter(slug__startswith="demo-ycp-learning-").count()),
            ("Learning materials", Material.objects.filter(title__startswith="DEMO YCP Material ").count()),
            ("Enrolments", Enrolment.objects.filter(activity__slug__startswith="demo-ycp-learning-").count()),
            ("Attendance", Attendance.objects.filter(enrolment__activity__slug__startswith="demo-ycp-learning-").count()),
            ("Discussion threads", DiscussionThread.objects.filter(title__startswith="DEMO YCP Discussion ").count()),
            ("Discussion replies", DiscussionReply.objects.filter(thread__title__startswith="DEMO YCP Discussion ").count()),
            ("Assessments", Assessment.objects.filter(title__startswith="DEMO YCP Assessment ").count()),
            ("Questions", Question.objects.filter(assessment__title__startswith="DEMO YCP Assessment ").count()),
            ("Answer options", AnswerOption.objects.filter(question__assessment__title__startswith="DEMO YCP Assessment ").count()),
            ("Assessment attempts", AssessmentAttempt.objects.filter(assessment__title__startswith="DEMO YCP Assessment ").count()),
            ("Submitted answers", SubmittedAnswer.objects.filter(attempt__assessment__title__startswith="DEMO YCP Assessment ").count()),
            ("Projects", Project.objects.filter(title__startswith="DEMO YCP Community Project ").count()),
            ("Milestones", ProjectMilestone.objects.filter(project__title__startswith="DEMO YCP Community Project ").count()),
            ("Tasks", ProjectTask.objects.filter(project__title__startswith="DEMO YCP Community Project ").count()),
            ("Evidence", Evidence.objects.filter(title__startswith="DEMO YCP Evidence ").count()),
            ("Evidence reviews", EvidenceReview.objects.filter(evidence__title__startswith="DEMO YCP Evidence ").count()),
            ("Achievements", Achievement.objects.filter(name__startswith="DEMO YCP Achievement ").count()),
            ("User achievements", UserAchievement.objects.filter(achievement__name__startswith="DEMO YCP Achievement ").count()),
            ("Point transactions", PointTransaction.objects.filter(reference__startswith="demo-ycp-points-").count()),
            ("Certificates", Certificate.objects.filter(certificate_number__startswith="DEMO-YCP-CERT-").count()),
            ("Rewards", Reward.objects.filter(name__startswith="DEMO YCP Reward ").count()),
            ("Notifications", Notification.objects.filter(title__startswith="DEMO YCP Notification ").count()),
            ("Audit logs", AuditLog.objects.filter(action="demo.sample_created").count()),
            ("Sync operations", SyncOperation.objects.filter(operation_type="demo.sample_operation").count()),
        ]
        self.stdout.write(self.style.SUCCESS("YCP sample data created/verified successfully."))
        for label, value in summary:
            self.stdout.write(f"{label}: {value}")
        self.stdout.write(self.style.WARNING(f"Demo account password for the fictional accounts: {DEMO_PASSWORD}"))
        self.stdout.write("All generated records are fictional and labelled DEMO. Existing records were not deleted.")
