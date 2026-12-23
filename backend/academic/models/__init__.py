"""
نظام النماذج الأكاديمية المقسم والممنهج (Modular Academic Models):
1. common: النماذج العامة والمشتركة (الطلاب، السنوات، المنظمات، الفترات، المواد والدروس)
2. schools: نماذج المدارس والتعليم العام (School*)
3. universities: نماذج الجامعات والكليات والأقسام (University*)
4. institutes: نماذج المعاهد ومراكز التدريب (مجهزة للمستقبل)
"""

# 1. المشتركات (Common)
from .common.BaseSyncModel import BaseSyncModel
from .common.AcademicYear import AcademicYear
from .common.Religion import Religion
from .common.StudentClassification import StudentClassification
from .common.Guardian import Guardian
from .common.Student import Student
from .common.LearningOutcome import LearningOutcome

# Models moved to universities (stubs remain in common for backward compat)
from .universities.UniversitySubject import UniversitySubject
from .universities.UniversityUnit import UniversityUnit
from .universities.UniversityLesson import UniversityLesson
from .universities.UniversityExamPeriod import UniversityExamPeriod

# Backward compatibility aliases for old common names
Subject = UniversitySubject
Unit = UniversityUnit
Lesson = UniversityLesson
ExamPeriod = UniversityExamPeriod

# 2. المدارس (Schools)
from .schools.SchoolLevel import SchoolLevel
from .schools.SchoolTrack import SchoolTrack
from .schools.SchoolClassTrack import SchoolClassTrack
from .schools.SchoolSubject import SchoolSubject
from .schools.SchoolClassSubject import SchoolClassSubject
from .schools.SchoolUnit import SchoolUnit
from .schools.SchoolLesson import SchoolLesson
from .schools.SchoolExamPeriod import SchoolExamPeriod
from .schools.SchoolLearningOutcome import SchoolLearningOutcome
from .schools.ExamCenter import ExamCenter
from .schools.ExamCommittee import ExamCommittee
from .schools.StudentEnrollment import StudentEnrollment
from .schools.StudentSeatAssignment import StudentSeatAssignment
from .schools.StudentSubjectEnrollment import StudentSubjectEnrollment
from .schools.SpecialCaseType import SpecialCaseType
from .schools.StudentSpecialCaseRecord import StudentSpecialCaseRecord
from .schools.SchoolResultApproval import SchoolResultApproval
from .schools.SchoolTypeOfGrade import SchoolTypeOfGrade
from .schools.SchoolMarksSystem import SchoolMarksSystem
from .schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlan
from .schools.Estimate import Estimate
from .schools.SchoolSection import SchoolSection
from .schools.SchoolDistribution import SchoolDistribution
from .schools.SchoolClassDocument import SchoolClassDocument
from .schools.StudentDocument import StudentDocument

# Aliases for Schools
Level = SchoolLevel
Track = SchoolTrack
ClassTrack = SchoolClassTrack
ClassSubject = SchoolClassSubject

# 3. الجامعات (Universities)
from .universities.UniversityCollege import UniversityCollege
from .universities.UniversityCollegeBranch import UniversityCollegeBranch
from .universities.UniversityCollegeSettings import UniversityCollegeSettings
from .universities.UniversityDepartment import UniversityDepartment
from .universities.UniversitySpecialization import UniversitySpecialization
from .universities.UniversitySpecializationBranch import UniversitySpecializationBranch
from .universities.UniversityLevel import UniversityLevel
from .universities.UniversityCourse import UniversityCourse
from .universities.UniversityCourseTopic import UniversityCourseTopic
from .universities.UniversityCourseCLO import UniversityCourseCLO
from .universities.UniversitySemester import UniversitySemester
from .universities.UniversitySemesterSubject import UniversitySemesterSubject
from .universities.UniversityStudySystem import UniversityStudySystem
from .universities.UniversityGradingSystem import UniversityGradingSystem
from .universities.UniversityGradeDistribution import UniversityGradeDistribution
from .universities.UniversityTypeOfGrade import UniversityTypeOfGrade

# Aliases for Universities
College = UniversityCollege
CollegeBranch = UniversityCollegeBranch
CollegeSettings = UniversityCollegeSettings
Department = UniversityDepartment
Specialization = UniversitySpecialization
SpecializationBranch = UniversitySpecializationBranch
EducationalLevels = UniversityLevel
CourseTopic = UniversityCourseTopic
CourseCLO = UniversityCourseCLO
Semester = UniversitySemester
SemesterSubject = UniversitySemesterSubject
StudeySystem = UniversityStudySystem
StudySystem = UniversityStudySystem
GradingSystem = UniversityGradingSystem
GradeDistribution = UniversityGradeDistribution
TypeOfGrade = UniversityTypeOfGrade

# 4. المعاهد (Institutes)
from .institutes import *

__all__ = [
    # Common
    'BaseSyncModel',
    'AcademicYear',
    'Religion',
    'StudentClassification',
    'Guardian',
    'Student',
    'LearningOutcome',

    # University Models (previously in common)
    'UniversitySubject',
    'UniversityUnit',
    'UniversityLesson',
    'UniversityExamPeriod',
    # Backward compat aliases
    'ExamPeriod',
    'Subject',
    'Unit',
    'Lesson',

    # Schools (New Standard)
    'SchoolLevel',
    'SchoolTrack',
    'SchoolClassTrack',
    'SchoolSubject',
    'SchoolClassSubject',
    'SchoolUnit',
    'SchoolLesson',
    'SchoolExamPeriod',
    'SchoolLearningOutcome',
    'ExamCenter',
    'ExamCommittee',
    'StudentEnrollment',
    'StudentSeatAssignment',
    'StudentSubjectEnrollment',
    'SpecialCaseType',
    'StudentSpecialCaseRecord',
    'SchoolResultApproval',
    'SchoolTypeOfGrade',
    'SchoolMarksSystem',
    'SchoolMarksDistributionPlan',
    'Estimate',
    'SchoolSection',
    'SchoolDistribution',
    'SchoolClassDocument',
    'StudentDocument',
    # Schools (Aliases)
    'Level',
    'Track',
    'ClassTrack',
    'ClassSubject',

    # Universities (New Standard)
    'UniversityCollege',
    'UniversityCollegeBranch',
    'UniversityCollegeSettings',
    'UniversityDepartment',
    'UniversitySpecialization',
    'UniversitySpecializationBranch',
    'UniversityLevel',
    'UniversityCourse',
    'UniversityCourseTopic',
    'UniversityCourseCLO',
    'UniversitySemester',
    'UniversitySemesterSubject',
    'UniversityStudySystem',
    'UniversityGradingSystem',
    'UniversityGradeDistribution',
    'UniversityTypeOfGrade',
    # Universities (Aliases)
    'College',
    'CollegeBranch',
    'CollegeSettings',
    'Department',
    'Specialization',
    'SpecializationBranch',
    'EducationalLevels',
    'CourseTopic',
    'CourseCLO',
    'Semester',
    'SemesterSubject',
    'StudeySystem',
    'StudySystem',
    'GradingSystem',
    'GradeDistribution',
    'TypeOfGrade',

    # Institutes
    'InstituteField',
    'InstituteEducationSystem',
    'InstituteSpecialization',
    'InstituteLevel',
    'InstituteSemester',
    'InstituteCurriculum',
    'InstituteSubject',
    'InstituteCurriculumSubject',
    'InstituteUnit',
    'InstituteLesson',
]

