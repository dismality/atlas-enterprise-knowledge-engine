from atlas.domain import Classification, UserContext


def test_department_and_clearance_are_both_required() -> None:
    user = UserContext("u-1", "Alex", "Operations", Classification.CONFIDENTIAL)

    assert user.can_access("Company", Classification.INTERNAL)
    assert user.can_access("Operations", Classification.CONFIDENTIAL)
    assert not user.can_access("People", Classification.CONFIDENTIAL)
    assert not user.can_access("Operations", Classification.RESTRICTED)


def test_admin_can_access_all_classifications() -> None:
    admin = UserContext("admin", "Priya", "Company", Classification.INTERNAL, is_admin=True)

    assert admin.can_access("Security", Classification.RESTRICTED)
