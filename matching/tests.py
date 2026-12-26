from django.test import TestCase
from django.contrib.auth.models import User
from accounts.models import Profile, UserRole, CandidateProfile, CandidateSkill, EducationLevel, ProficiencyLevel
from jobs.models import Skill, Job, JobSkill, SkillCategory, JobType
from matching.services import JobMatchingService


class MatchingEngineTestCase(TestCase):
    def setUp(self):
        # 1. Create skills
        self.skills = {}
        for name in ['Python', 'Django', 'PostgreSQL', 'REST API', 'Docker', 'Redis']:
            self.skills[name] = Skill.objects.create(name=name, category=SkillCategory.BACKEND)

        # 2. Recruiter & Job
        self.recruiter_user = User.objects.create_user(username='recruiter_test', password='password123')
        self.job = Job.objects.create(
            recruiter=self.recruiter_user,
            title='Senior Backend Engineer',
            company_name='TestCorp',
            min_experience_years=3,
            min_education_level=EducationLevel.BACHELOR,
            job_type=JobType.FULL_TIME
        )
        # All 6 required
        for skill in self.skills.values():
            JobSkill.objects.create(job=self.job, skill=skill, is_required=True)

        # 3. Candidate Alex (4 skills: Python, Django, PostgreSQL, REST API)
        self.cand_user = User.objects.create_user(username='alex_test', password='password123')
        self.cand_profile = CandidateProfile.objects.create(
            user=self.cand_user,
            headline='Backend Engineer',
            years_of_experience=4,
            education_level=EducationLevel.BACHELOR
        )
        for name in ['Python', 'Django', 'PostgreSQL', 'REST API']:
            CandidateSkill.objects.create(
                candidate=self.cand_profile,
                skill=self.skills[name],
                proficiency=ProficiencyLevel.ADVANCED,
                years_practiced=3
            )

    def test_alex_match_score_and_gap(self):
        """Verifies candidate with 4/6 skills gets 66.7% skill score and exact matched/missing lists."""
        service = JobMatchingService()
        breakdown = service.calculate_match(self.cand_profile, self.job)

        self.assertEqual(len(breakdown.matched_skills), 4)
        self.assertIn('Python', breakdown.matched_skills)
        self.assertIn('Django', breakdown.matched_skills)
        self.assertIn('PostgreSQL', breakdown.matched_skills)
        self.assertIn('REST API', breakdown.matched_skills)
        self.assertEqual(len(breakdown.missing_skills), 2)
        self.assertIn('Docker', breakdown.missing_skills)
        self.assertIn('Redis', breakdown.missing_skills)
        self.assertAlmostEqual(breakdown.skill_score, 66.7, places=1)
        self.assertEqual(breakdown.experience_score, 100.0)
        self.assertEqual(breakdown.education_score, 100.0)
        self.assertAlmostEqual(breakdown.total_score, 80.0, places=1)

    def test_custom_weights_are_used(self):
        service = JobMatchingService({
            'SKILL': 0.5,
            'EXPERIENCE': 0.25,
            'EDUCATION': 0.25,
        })
        breakdown = service.calculate_match(self.cand_profile, self.job)
        self.assertAlmostEqual(breakdown.total_score, 83.35, places=1)

    def test_rejects_weights_that_do_not_sum_to_one(self):
        with self.assertRaisesRegex(ValueError, "sum to 1.0"):
            JobMatchingService({'SKILL': 0.6, 'EXPERIENCE': 0.3, 'EDUCATION': 0.2})

    def test_rejects_negative_weights(self):
        with self.assertRaisesRegex(ValueError, "non-negative"):
            JobMatchingService({'SKILL': 1.2, 'EXPERIENCE': -0.1, 'EDUCATION': -0.1})

    def test_rejects_non_finite_weights(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            JobMatchingService({'SKILL': float("nan"), 'EXPERIENCE': 0.2, 'EDUCATION': 0.2})

    def test_rejects_missing_or_unknown_weight_names(self):
        with self.assertRaisesRegex(ValueError, "exactly"):
            JobMatchingService({'SKILL': 0.6, 'EXPERIENCE': 0.4, 'BONUS': 0.0})
