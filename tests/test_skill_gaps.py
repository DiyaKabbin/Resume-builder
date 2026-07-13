import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from writer_agent import compute_skill_gaps


def test_exact_skill_match_not_flagged_as_gap():
    """A skill you genuinely have, worded identically to the JD, should never
    appear as a gap."""
    jd_analysis = {"normalized_skills": ["python"]}
    your_skills = [{"name": "Python"}]
    assert compute_skill_gaps(jd_analysis, your_skills) == []


def test_react_js_matches_react():
    """Regression test for the real bug we found: JD says 'React JS', you have
    'React' - these are the same skill and should NOT be flagged as a gap."""
    jd_analysis = {"normalized_skills": ["react js"]}
    your_skills = [{"name": "React"}]
    assert compute_skill_gaps(jd_analysis, your_skills) == []


def test_java_is_not_confused_with_javascript():
    """Regression test for the real bug we found: 'java' is a substring of
    'javascript' but they are NOT the same skill - Java should still be
    flagged as a genuine gap even if you have JavaScript."""
    jd_analysis = {"normalized_skills": ["java"]}
    your_skills = [{"name": "JavaScript"}]
    assert compute_skill_gaps(jd_analysis, your_skills) == ["java"]


def test_genuine_gap_is_correctly_flagged():
    """A skill the JD wants that you truly don't have anywhere should show
    up as a gap."""
    jd_analysis = {"normalized_skills": ["spring boot"]}
    your_skills = [{"name": "Python"}, {"name": "React"}]
    assert compute_skill_gaps(jd_analysis, your_skills) == ["spring boot"]


def test_multiple_gaps_returned_sorted():
    jd_analysis = {"normalized_skills": ["aws", "java", "sql"]}
    your_skills = [{"name": "Python"}]
    assert compute_skill_gaps(jd_analysis, your_skills) == ["aws", "java", "sql"]