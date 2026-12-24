from scripts import compare


def test_difference_marks_each_side():
    lines = compare.difference("milk\neggs", "milk\nbread", "a", "b").splitlines()
    assert "-eggs" in lines and "+bread" in lines and " milk" in lines
