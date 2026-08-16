"""Phase 1 student fixtures (Amendment 002 A1).

Student A: Mathematics + sz_junior_math + shenzhen_zhongkao.
Student B: empty subjects / packs, guangdong_gaokao placeholder.
"""

from __future__ import annotations

from uuid import UUID

from ailos_domain.identity import Account
from ailos_domain.student import Student, StudentProfile, register_student
from ailos_domain.subjects import (
    CONTENT_PACK_SZ_JUNIOR_MATH,
    Stage,
    Subject,
    TargetExam,
)

# Stable ids aligned with apps/web mock student_profile.json (student A).
STUDENT_A_ID = UUID("11111111-1111-4111-8111-111111111111")
ACCOUNT_A_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")

STUDENT_B_ID = UUID("22222222-2222-4222-8222-222222222222")
ACCOUNT_B_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


def student_a_profile() -> StudentProfile:
    return StudentProfile(
        enabled_subjects=frozenset({Subject.MATHEMATICS.value}),
        target_exam=TargetExam.SHENZHEN_ZHONGKAO.value,
        stage=Stage.JUNIOR_7_9.value,
        content_packs_enabled=frozenset({CONTENT_PACK_SZ_JUNIOR_MATH}),
    )


def student_b_profile() -> StudentProfile:
    return StudentProfile(
        enabled_subjects=frozenset(),
        target_exam=TargetExam.GUANGDONG_GAOKAO.value,
        stage=Stage.SENIOR_10_12.value,
        content_packs_enabled=frozenset(),
    )


def load_student_a() -> Student:
    result = register_student(
        Account.create(account_id=ACCOUNT_A_ID),
        student_a_profile(),
        student_id=STUDENT_A_ID,
    )
    return result.student


def load_student_b() -> Student:
    result = register_student(
        Account.create(account_id=ACCOUNT_B_ID),
        student_b_profile(),
        student_id=STUDENT_B_ID,
    )
    return result.student
