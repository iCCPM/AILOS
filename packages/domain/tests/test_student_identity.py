"""TP-02: Account ≠ Student; enabled_subjects isolation (A1 / C-USER-VS-TWIN)."""

from __future__ import annotations

import dataclasses

import pytest

from ailos_domain.fixtures import (
    ACCOUNT_A_ID,
    ACCOUNT_B_ID,
    STUDENT_A_ID,
    STUDENT_B_ID,
    load_student_a,
    load_student_b,
    student_a_profile,
    student_b_profile,
)
from ailos_domain.identity import Account
from ailos_domain.student import (
    SubjectNotEnabledError,
    register_student,
)
from ailos_domain.subjects import (
    CONTENT_PACK_SZ_JUNIOR_MATH,
    Subject,
    TargetExam,
)


def test_account_has_no_learning_fields() -> None:
    account = Account.create()
    names = {f.name for f in dataclasses.fields(account)}
    forbidden = {
        "enabled_subjects",
        "target_exam",
        "mastery",
        "mastery_records",
        "content_packs_enabled",
    }
    assert names.isdisjoint(forbidden)
    assert names == {"account_id"}


def test_register_student_does_not_write_mastery() -> None:
    account = Account.create()
    result = register_student(account, student_a_profile())
    assert result.account.account_id == account.account_id
    assert result.student.account_id == account.account_id
    assert result.student.mastery_records == ()
    assert result.mastery_written is False


def test_student_a_enables_math_and_zhongkao_pack() -> None:
    student = load_student_a()
    assert student.student_id == STUDENT_A_ID
    assert student.account_id == ACCOUNT_A_ID
    assert Subject.MATHEMATICS.value in student.enabled_subjects
    assert student.target_exam == TargetExam.SHENZHEN_ZHONGKAO.value
    assert CONTENT_PACK_SZ_JUNIOR_MATH in student.content_packs_enabled
    assert student.can_activate_goal_for_subject(Subject.MATHEMATICS)
    student.assert_can_activate_goal_for_subject("Mathematics")


def test_student_b_empty_subjects_blocks_all_goal_activation() -> None:
    student = load_student_b()
    assert student.student_id == STUDENT_B_ID
    assert student.account_id == ACCOUNT_B_ID
    assert student.enabled_subjects == frozenset()
    assert student.content_packs_enabled == frozenset()
    assert student.target_exam == TargetExam.GUANGDONG_GAOKAO.value
    # No enabled subject → cannot activate Mathematics or any other Goal subject.
    assert not student.can_activate_goal_for_subject(Subject.MATHEMATICS)
    assert not student.can_activate_goal_for_subject(Subject.ENGLISH)
    with pytest.raises(SubjectNotEnabledError):
        student.assert_can_activate_goal_for_subject(Subject.MATHEMATICS)
    with pytest.raises(SubjectNotEnabledError):
        student.assert_can_activate_goal_for_subject(Subject.ENGLISH)


def test_config_isolation_between_a_and_b() -> None:
    a = load_student_a()
    b = load_student_b()
    assert a.enabled_subjects != b.enabled_subjects
    assert a.can_activate_goal_for_subject(Subject.MATHEMATICS)
    assert not b.can_activate_goal_for_subject(Subject.MATHEMATICS)
    # A still cannot activate non-enabled subjects (A1: enablement is config).
    assert not a.can_activate_goal_for_subject(Subject.ENGLISH)
    with pytest.raises(SubjectNotEnabledError):
        a.assert_can_activate_goal_for_subject(Subject.ENGLISH)


def test_profile_dict_matches_schema_fields() -> None:
    profile = load_student_a().to_profile_dict()
    assert set(profile) == {
        "student_id",
        "enabled_subjects",
        "target_exam",
        "stage",
        "content_packs_enabled",
    }
    assert profile["enabled_subjects"] == ["Mathematics"]
    assert student_b_profile().enabled_subjects == frozenset()
