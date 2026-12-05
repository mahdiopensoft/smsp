from .SchoolStage import SchoolStageSerializer
from .SchoolLevel import SchoolLevelSerializer
from .SchoolTrack import SchoolTrackSerializer
from .SchoolClassTrack import SchoolClassTrackSerializer
from .SchoolSubject import SchoolSubjectSerializer
from .SchoolClassSubject import SchoolClassSubjectSerializer
from .SchoolUnit import SchoolUnitSerializer
from .SchoolLesson import SchoolLessonSerializer
from .SchoolExamPeriod import SchoolExamPeriodSerializer
from .SchoolLearningOutcome import SchoolLearningOutcomeSerializer
from .SchoolSection import SchoolSectionSerializer
from .ExamCenter import ExamCenterSerializer
from .ExamCommittee import ExamCommitteeSerializer
from .SchoolCenterDistribution import SchoolCenterDistributionSerializer
from .StudentEnrollment import StudentEnrollmentSerializer
from .StudentSeatAssignment import StudentSeatAssignmentSerializer

# Compatibility aliases
EducationalStageSerializer = SchoolStageSerializer
LevelSerializer = SchoolLevelSerializer
TrackSerializer = SchoolTrackSerializer
ClassTrackSerializer = SchoolClassTrackSerializer
ClassSubjectSerializer = SchoolClassSubjectSerializer

__all__ = [
    # New School standard names
    'SchoolStageSerializer',
    'SchoolLevelSerializer',
    'SchoolTrackSerializer',
    'SchoolClassTrackSerializer',
    'SchoolSubjectSerializer',
    'SchoolClassSubjectSerializer',
    'SchoolUnitSerializer',
    'SchoolLessonSerializer',
    'SchoolExamPeriodSerializer',
    'SchoolLearningOutcomeSerializer',
    'SchoolSectionSerializer',
    'ExamCenterSerializer',
    'ExamCommitteeSerializer',
    'SchoolCenterDistributionSerializer',
    'StudentEnrollmentSerializer',
    'StudentSeatAssignmentSerializer',
    # Aliases
    'EducationalStageSerializer',
    'LevelSerializer',
    'TrackSerializer',
    'ClassTrackSerializer',
    'ClassSubjectSerializer',
]
