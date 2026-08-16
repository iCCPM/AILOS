"""TP-36: student_profile enum validation (no silent illegal persist)."""

from __future__ import annotations

import pytest

from ailos_domain.subjects import (
    CONTENT_PACK_SZ_JUNIOR_MATH,
    StudentProfileValidationError,
    published_content_packs,
    subject_values,
    validate_student_profile_enums,
)


def test_published_content_packs_phase1() -> None:
    assert published_content_packs() == frozenset({CONTENT_PACK_SZ_JUNIOR_MATH})
    assert "Mathematics" in subject_values()


def test_validate_accepts_fixture_a_values() -> None:
    validate_student_profile_enums(
        enabled_subjects=["Mathematics"],
        target_exam="shenzhen_zhongkao",
        stage="junior_7_9",
        content_packs_enabled=[CONTENT_PACK_SZ_JUNIOR_MATH],
    )


def test_validate_rejects_chinese_subject() -> None:
    with pytest.raises(StudentProfileValidationError) as ei:
        validate_student_profile_enums(enabled_subjects=["数学"])
    assert ei.value.field == "enabled_subjects"
    assert "数学" in ei.value.illegal_values


def test_validate_rejects_chinese_exam() -> None:
    with pytest.raises(StudentProfileValidationError) as ei:
        validate_student_profile_enums(target_exam="深圳中考")
    assert ei.value.field == "target_exam"


def test_validate_rejects_bad_stage() -> None:
    with pytest.raises(StudentProfileValidationError) as ei:
        validate_student_profile_enums(stage="初中 7-9 年级")
    assert ei.value.field == "stage"


def test_validate_rejects_chinese_content_pack() -> None:
    with pytest.raises(StudentProfileValidationError) as ei:
        validate_student_profile_enums(content_packs_enabled=["深圳初中数学"])
    assert ei.value.field == "content_packs_enabled"


def test_empty_subjects_and_packs_ok() -> None:
    validate_student_profile_enums(
        enabled_subjects=[],
        content_packs_enabled=[],
        target_exam="guangdong_gaokao",
        stage="senior_10_12",
    )
