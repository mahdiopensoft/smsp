from .SchoolLevel import SchoolLevel
from .SchoolTrack import SchoolTrack
from .SchoolClassTrack import SchoolClassTrack
from .SchoolSubject import SchoolSubject
from .SchoolClassSubject import SchoolClassSubject
from .SchoolUnit import SchoolUnit
from .SchoolLesson import SchoolLesson
from .SchoolExamPeriod import SchoolExamPeriod
from .SchoolLearningOutcome import SchoolLearningOutcome
from .SchoolSection import SchoolSection
from .ExamCenter import ExamCenter
from .ExamCommittee import ExamCommittee
from .SchoolCenterDistribution import SchoolCenterDistribution
from .StudentEnrollment import StudentEnrollment
from .StudentSeatAssignment import StudentSeatAssignment

# Compatibility aliases
Level = SchoolLevel
Track = SchoolTrack
ClassTrack = SchoolClassTrack
ClassSubject = SchoolClassSubject

__all__ = [
    # New School standard names
    'SchoolLevel',
    'SchoolTrack',
    'SchoolClassTrack',
    'SchoolSubject',
    'SchoolClassSubject',
    'SchoolUnit',
    'SchoolLesson',
    'SchoolExamPeriod',
    'SchoolLearningOutcome',
    'SchoolSection',
    'ExamCenter',
    'ExamCommittee',
    'SchoolCenterDistribution',
    'StudentEnrollment',
    'StudentSeatAssignment',
    # Aliases
    'Level',
    'Track',
    'ClassTrack',
    'ClassSubject',
]
